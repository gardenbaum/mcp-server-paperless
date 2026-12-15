"""Schema guard: a MockTransport that checks requests and responses against the vendored schema.

Adapter tests build their httpx2 client on `SchemaGuardedTransport(handler)`. Each request the
adapter sends and each response the handler returns is validated with openapi-core against
docs/vendor/paperless/openapi.json (Paperless 3.6.1); any mismatch raises `SchemaViolationError`,
which fails the test. On top of what openapi-core checks, query parameters the operation does not
declare are rejected, so a misspelt filter cannot pass silently.

Deliberate deviations from the schema are listed below, each with its reason.
"""

import contextlib
import json
import re
from collections.abc import Callable, Collection, Mapping
from datetime import datetime
from email.parser import BytesParser
from email.policy import default
from http import HTTPStatus
from pathlib import Path
from typing import TYPE_CHECKING, cast
from urllib.parse import parse_qs

import httpx2
from observation import RESPONSES, Operation, record
from openapi_core import Config, OpenAPI
from openapi_core.datatypes import RequestParameters
from openapi_core.templating.paths.exceptions import PathError
from openapi_core.templating.paths.finders import APICallPathFinder
from werkzeug.datastructures import Headers, ImmutableMultiDict

if TYPE_CHECKING:
    from email.message import MIMEPart

    from openapi_core.templating.datatypes import TemplateResult

SCHEMA_PATH = Path(__file__).parents[2] / "docs" / "vendor" / "paperless" / "openapi.json"

FULL_PERMS_REASON = (
    "the update serializers honour it like the retrieve ones and then answer the grants (PLMCP-28)"
)
VERSION_REASON = "documented in api.md, missing from the generated parameters (PLMCP-74)"

# Query parameters an operation accepts although the generated schema omits them:
# (method, path template) -> {parameter: reason}.
UNDECLARED_QUERY_PARAMETERS: Mapping[tuple[str, str], Mapping[str, str]] = {
    ("GET", "/api/documents/"): {
        "more_like_id": "documented in api.md, missing from the generated parameters (PLMCP-3)",
        "all": "documented in api.md, missing from the generated parameters (PLMCP-3)",
    },
    ("GET", "/api/documents/{id}/"): {"version": VERSION_REASON},
    ("GET", "/api/documents/{id}/download/"): {"version": VERSION_REASON},
    ("GET", "/api/documents/{id}/metadata/"): {"version": VERSION_REASON},
    ("PATCH", "/api/documents/{id}/"): {
        "fields": (
            "the update serializer honours it like the retrieve one; without it the answer "
            "carries the whole OCR text (PLMCP-16)"
        ),
        "version": VERSION_REASON,
        "full_perms": FULL_PERMS_REASON,
    },
    # The view serves it like the others (PassUserMixin); its schema has no body (PLMCP-78).
    ("GET", "/api/trash/"): {"full_perms": FULL_PERMS_REASON},
    # It uses the filter set of the list, its schema declares none (PLMCP-89).
    ("GET", "/api/tasks/status_counts/"): dict.fromkeys(
        (
            *("acknowledged", "date_created_after", "date_created_before", "name", "owner"),
            *("result", "task_type", "trigger_source"),
        ),
        "the view applies PaperlessTaskFilterSet but status and is_complete (PLMCP-89)",
    ),
    ("PATCH", "/api/tags/{id}/"): {"full_perms": FULL_PERMS_REASON},
    ("PATCH", "/api/correspondents/{id}/"): {"full_perms": FULL_PERMS_REASON},
    ("PATCH", "/api/document_types/{id}/"): {"full_perms": FULL_PERMS_REASON},
    ("PATCH", "/api/storage_paths/{id}/"): {"full_perms": FULL_PERMS_REASON},
    # Read in the source and proven live: the views are served like the others (PassUserMixin).
    **{
        (method, f"{path}{{id}}/"): {"full_perms": FULL_PERMS_REASON}
        for method in ("GET", "PATCH")
        for path in ("/api/mail_accounts/", "/api/mail_rules/")
    },
    ("PATCH", "/api/saved_views/{id}/"): {"full_perms": FULL_PERMS_REASON},
}
# Query parameters the schema declares with the wrong type: (method, path template) ->
# {parameter: reason}. Their value is not type-checked (the name must still be declared).
MISTYPED_QUERY_PARAMETERS: Mapping[tuple[str, str], Mapping[str, str]] = {
    ("GET", "/api/documents/"): {
        "shared_by__id": (
            "declared boolean, but SharedByUser filters the documents the user with this id "
            "owns and shared; the web UI sends the user id (PLMCP-25)"
        ),
    },
}
# Multipart requests: (method, path template) -> reason. openapi-core reads every field of a form
# as text and does not convert it to the declared type, so it fails integers; Paperless takes a
# plain date for a `date-time` field. Their fields are checked by `_form_errors` instead: declared
# names, required ones present, integers and date(-time)s that parse.
FORM_REQUESTS: Mapping[tuple[str, str], str] = {
    ("POST", "/api/documents/post_document/"): (
        "form values are text, and `created` accepts a plain date (PLMCP-18)"
    ),
    ("POST", "/api/documents/{id}/update_version/"): (
        "openapi-core lets a form carry fields the schema does not declare (PLMCP-24)"
    ),
}
# Responses whose body the generated schema describes wrongly: (method, path template, status) ->
# reason. Their bodies are not checked; the live contract suite (tests/contract) checks the
# adapter against the real ones instead.
WRONG_RESPONSE_SCHEMAS: Mapping[tuple[str, str, int], str] = {
    ("POST", "/api/documents/{id}/run-zone-ocr/", 200): (
        "3.6.1 documents task_id and reason as required; its serializer marks both optional: a "
        "queued run has no reason, a skipped one no task_id (read in the 3.6.1 source, PLMCP-124)"
    ),
    ("GET", "/api/trash/", 200): (
        "3.6.1 documents the trash as a document list that requires `permissions` and an integer "
        "`root_document`; it answers without `permissions` and with `root_document` null for a "
        "root (probed live, PLMCP-123)"
    ),
    ("DELETE", "/api/documents/{id}/versions/{version_id}/", 200): (
        "3.5.1 answers {result, current_version_id}; the schema documents 204 without a body "
        "(PLMCP-24)"
    ),
    ("DELETE", "/api/documents/{id}/versions/{version_id}/", 400): (
        "deleting the root version is answered with HttpResponseBadRequest, text/html (PLMCP-24)"
    ),
    ("POST", "/api/documents/merge_as_versions/", 403): (
        "a user without the change permission is answered with HttpResponseForbidden, text/html "
        "(PLMCP-24)"
    ),
    ("POST", "/api/documents/rotate/", 403): (
        "a user who may not change the documents is answered with HttpResponseForbidden, "
        "text/html (PLMCP-23)"
    ),
    ("POST", "/api/documents/merge/", 403): (
        "a user who may not change the documents is answered with HttpResponseForbidden, "
        "text/html (PLMCP-23)"
    ),
    ("POST", "/api/documents/edit_pdf/", 403): (
        "a user who may not change the documents is answered with HttpResponseForbidden, "
        "text/html (PLMCP-23)"
    ),
    ("POST", "/api/documents/remove_password/", 403): (
        "a user who may not change the documents is answered with HttpResponseForbidden, "
        "text/html (PLMCP-23)"
    ),
    ("POST", "/api/documents/reprocess/", 403): (
        "a user who may not change the documents is answered with HttpResponseForbidden, "
        "text/html (PLMCP-23)"
    ),
    ("POST", "/api/documents/edit_pdf/", 400): (
        "a PDF edit that fails (a wrong password, a file that is not a PDF) is answered with "
        "HttpResponseBadRequest, text/html; field errors are DRF JSON as usual (PLMCP-23)"
    ),
    ("POST", "/api/documents/remove_password/", 400): (
        "a password removal that fails (wrong password, not a PDF) is answered with "
        "HttpResponseBadRequest, text/html; field errors are DRF JSON as usual (PLMCP-23)"
    ),
    ("GET", "/api/documents/", 200): (
        "`fields=` drops properties the schema requires, and custom field values can be booleans "
        "and id lists, which the value's oneOf omits (PLMCP-10)"
    ),
    ("GET", "/api/documents/{id}/", 200): (
        "`fields=` drops properties the schema requires, and custom field values can be booleans "
        "and id lists, which the value's oneOf omits (PLMCP-11)"
    ),
    ("PATCH", "/api/documents/{id}/", 200): (
        "`fields=` drops properties the schema requires, and custom field values can be booleans "
        "and id lists, which the value's oneOf omits (PLMCP-16)"
    ),
    ("POST", "/api/tags/", 201): (
        "3.5.1 answers a created tag without the `document_count` the schema requires (PLMCP-16)"
    ),
    ("POST", "/api/correspondents/", 201): (
        "3.5.1 answers a created correspondent without `document_count`, `last_correspondence` "
        "and `permissions`, which the schema requires (PLMCP-19)"
    ),
    ("POST", "/api/document_types/", 201): (
        "3.5.1 answers a created document type without `document_count` and `permissions`, "
        "which the schema requires (PLMCP-19)"
    ),
    ("POST", "/api/storage_paths/", 201): (
        "3.5.1 answers a created storage path without the `document_count` the schema requires "
        "(PLMCP-19)"
    ),
    ("POST", "/api/custom_fields/", 201): (
        "3.5.1 answers a created custom field without the `document_count` the schema requires "
        "(PLMCP-19)"
    ),
    ("PATCH", "/api/correspondents/{id}/", 200): (
        "3.5.1 answers an updated correspondent without `last_correspondence` and `permissions`, "
        "which the schema requires (PLMCP-19)"
    ),
    ("PATCH", "/api/document_types/{id}/", 200): (
        "3.5.1 answers an updated document type without the `permissions` the schema requires "
        "(PLMCP-19)"
    ),
    ("GET", "/api/correspondents/{id}/", 200): (
        "3.5.1 answers a correspondent without `last_correspondence` and `permissions`, which "
        "the schema requires (PLMCP-19)"
    ),
    ("GET", "/api/document_types/{id}/", 200): (
        "3.5.1 answers a document type without the `permissions` the schema requires (PLMCP-19)"
    ),
    ("GET", "/api/documents/{id}/history/", 200): (
        "3.5.1 answers a bare list, not the paginated envelope of the schema, and a null actor "
        "for system changes (PLMCP-11)"
    ),
    ("GET", "/api/documents/{id}/root/", 403): (
        "a document the user may not see is answered with HttpResponseForbidden, text/html "
        "(documents/views.py of 3.5.1, PLMCP-77)"
    ),
    ("GET", "/api/documents/{id}/thumb/", 403): (
        "a document the user may not see is answered with HttpResponseForbidden, text/html "
        "(PLMCP-12)"
    ),
    ("GET", "/api/documents/{id}/download/", 403): (
        "a document the user may not see is answered with HttpResponseForbidden, text/html "
        "(PLMCP-12)"
    ),
    ("GET", "/api/documents/", 403): (
        "an unknown or hidden more_like_id is answered with HttpResponseForbidden, text/html "
        "(PLMCP-10)"
    ),
    ("POST", "/api/documents/chat/", 200): (
        "the chat streams text/event-stream, plain text then a metadata trailer; the schema "
        "describes a JSON ChatStreaming object (PLMCP-20)"
    ),
    ("POST", "/api/documents/chat/", 400): (
        "AI switched off and an unknown document are answered with HttpResponseBadRequest, "
        "text/html; the schema documents no error response (PLMCP-20)"
    ),
    ("POST", "/api/documents/chat/", 403): (
        "a document the user may not see is answered with HttpResponseForbidden, text/html "
        "(PLMCP-20)"
    ),
    ("POST", "/api/documents/bulk_edit/", 403): (
        "BulkEditView answers HttpResponseForbidden('Insufficient permissions'), text/html "
        "(PLMCP-22)"
    ),
    ("POST", "/api/documents/bulk_edit/", 400): (
        "BulkEditView answers HttpResponseBadRequest('Error performing bulk edit, check logs for "
        "more detail.'), text/html, when queueing fails (PLMCP-80.4)"
    ),
    ("POST", "/api/documents/delete/", 403): (
        "DeleteDocumentsView answers HttpResponseForbidden('Insufficient permissions'), text/html "
        "(PLMCP-80.2)"
    ),
    ("POST", "/api/bulk_edit_objects/", 403): (
        "BulkEditObjectsView answers HttpResponseForbidden('Insufficient permissions'), "
        "text/html (PLMCP-22)"
    ),
    ("POST", "/api/trash/", 403): (
        "TrashView answers a document the user may not delete with "
        "HttpResponseForbidden('Insufficient permissions'), text/html (PLMCP-27)"
    ),
    ("POST", "/api/mail_accounts/test/", 400): (
        "a failed login is answered with HttpResponseBadRequest('Unable to connect to server'), "
        "text/html; field errors are DRF JSON as usual (PLMCP-29)"
    ),
    ("POST", "/api/mail_accounts/test/", 403): (
        "a user who may not change the account is answered with "
        "HttpResponseForbidden('Insufficient permissions'), text/html (PLMCP-29)"
    ),
    ("GET", "/api/status/", 200): (
        "3.5.1 nests index, classifier and sanity check under `tasks` and sends null errors; "
        "the schema has them top-level and non-nullable (PLMCP-7)"
    ),
    ("POST", "/api/users/{id}/deactivate_totp/", 404): (
        "a user without one is answered with HttpResponseNotFound('TOTP not found'), text/html "
        "(PLMCP-83.4)"
    ),
    ("GET", "/api/status/", 403): (
        "SystemStatusView answers HttpResponseForbidden('Insufficient permissions'), text/html "
        "(PLMCP-7)"
    ),
    ("GET", "/api/ui_settings/", 200): (
        "3.5.1 answers {user, settings, permissions}; the schema has {id, settings} (PLMCP-7)"
    ),
    ("POST", "/api/ui_settings/", 200): (
        "3.5.1 answers {success: true}; the schema has {id, settings} (PLMCP-88.2)"
    ),
}
# Responses that may have no body at all: (method, path template, status) -> reason. One with a body
# is checked as usual.
EMPTY_RESPONSES: Mapping[tuple[str, str, int], str] = {
    ("POST", "/api/storage_paths/test/", 200): (
        "3.5.1 answers null with an empty body; the schema has a string (PLMCP-83.2)"
    ),
}
# Responses that lack a property the schema requires, which is filled in (as an empty object)
# before the body is validated, so that the rest of the body is still checked: (method, path
# template, status) -> (property, reason). A paged list is filled in each of its results.
_SAVED_VIEW_ENDPOINTS = (
    ("GET", "/api/saved_views/", 200),
    ("GET", "/api/saved_views/{id}/", 200),
    ("POST", "/api/saved_views/", 201),
    ("PATCH", "/api/saved_views/{id}/", 200),
)
_NO_PERMISSIONS = (
    "permissions",
    (
        "3.5.1 answers saved views without the `permissions` the schema requires unless the "
        "list asks for `full_perms` (PLMCP-25)"
    ),
)
OMITTED_RESPONSE_PROPERTIES: Mapping[tuple[str, str, int], tuple[str, str]] = dict.fromkeys(
    _SAVED_VIEW_ENDPOINTS, _NO_PERMISSIONS
)
# Responses to a `full_perms=true` request that carry `permissions` instead of the
# `user_can_change` the schema requires (PLMCP-28): the lists and the updates of the five objects.
_PERMISSION_PATHS = (
    "/api/documents/",
    "/api/tags/",
    "/api/correspondents/",
    "/api/document_types/",
    "/api/storage_paths/",
)
FULL_PERMS_RESPONSES: frozenset[tuple[str, str, int]] = frozenset(
    {("GET", path, 200) for path in _PERMISSION_PATHS}
    | {("PATCH", f"{path}{{id}}/", 200) for path in _PERMISSION_PATHS}
    # Mail objects are read one by one: their lists take no ids (PLMCP-81.5).
    | {
        (method, f"{path}{{id}}/", 200)
        for method in ("GET", "PATCH")
        for path in ("/api/mail_accounts/", "/api/mail_rules/", "/api/saved_views/")
    }
)
# Responses with a property that is null although the schema allows only an object there: the
# schema writes a nullable object as `allOf` plus `nullable`, which openapi-core cannot validate.
# The null is dropped (at any depth) before the body is checked, so the rest of it still is:
# (method, path template, status) -> (properties, reason).
_WORKFLOW_ENDPOINTS = (
    ("GET", "/api/workflows/", 200),
    ("GET", "/api/workflows/{id}/", 200),
    ("POST", "/api/workflows/", 201),
    ("PATCH", "/api/workflows/{id}/", 200),
    ("GET", "/api/workflow_actions/{id}/", 200),
)
_NULL_OBJECTS = (
    frozenset({"email", "webhook"}),
    (
        "3.5.1 answers `email` and `webhook` of an action as null where there is none; the "
        "schema's nullable `allOf` object cannot be validated (PLMCP-30)"
    ),
)
NULL_OBJECT_PROPERTIES: Mapping[tuple[str, str, int], tuple[frozenset[str], str]] = dict.fromkeys(
    _WORKFLOW_ENDPOINTS, _NULL_OBJECTS
)
# Endpoints that answer a file: (method, path template) -> reason. The schema declares their 200 as
# application/json (format binary), but Paperless sends the file with its own content type, so
# openapi-core cannot match it. Their 200 is checked for what every file response has instead: a
# non-JSON content type, an inline or attachment Content-Disposition and a body.
FILE_RESPONSES: Mapping[tuple[str, str], str] = {
    ("GET", "/api/documents/{id}/thumb/"): "the thumbnail is image/webp (PLMCP-12)",
    ("GET", "/api/documents/{id}/download/"): "the original or archive file as stored (PLMCP-12)",
}
# Requests whose custom field values the schema describes too narrowly (the value's oneOf omits
# booleans and id lists): (method, path template) -> reason. Such values are replaced by a
# string before the body is validated; the rest of the body is checked as usual.
NARROW_VALUE_REQUESTS: Mapping[tuple[str, str], str] = {
    ("PATCH", "/api/documents/{id}/"): (
        "custom field values can be booleans and id lists, which the value's oneOf omits (PLMCP-16)"
    ),
}
# drf-spectacular documents no error responses. Paperless (Django REST framework) answers 4xx with
# {"detail": "..."} or a map of field names to message lists; such bodies are checked for that shape
# instead. 5xx responses are not checked: proxies and the web server produce them, not the API.
DRF_ERROR_STATUSES = range(400, 500)
UNCHECKED_STATUSES = range(500, 600)

type Handler = Callable[[httpx2.Request], httpx2.Response]
type Json = dict[str, object]

# The vendored schema breaks one rule of the spec validator (a `default: ""` below `minLength: 1`)
# that does not matter for validating messages. None skips the spec check (OpenAPI.check_spec);
# the annotation of `spec_validator_cls` omits None.
_CONFIG = Config(spec_validator_cls=None)  # pyright: ignore[reportArgumentType] -- see above
_OPENAPI = OpenAPI.from_file_path(str(SCHEMA_PATH), config=_CONFIG)
_DOCUMENT = cast("Json", json.loads(SCHEMA_PATH.read_text(encoding="utf-8")))
_PATHS = cast("dict[str, Json]", _DOCUMENT["paths"])
_SCHEMAS = cast("dict[str, Json]", cast("Json", _DOCUMENT["components"])["schemas"])


class SchemaViolationError(AssertionError):
    """A request or response does not match the vendored Paperless schema."""


class _Request:
    """An httpx2 request in the shape of openapi-core's `Request` protocol."""

    def __init__(
        self, request: httpx2.Request, body: bytes | None = None, omit: Collection[str] = ()
    ) -> None:
        self._request: httpx2.Request = request
        self._body: bytes | None = body or request.content or None
        query = parse_qs(request.url.query.decode(), keep_blank_values=True)
        self.parameters: RequestParameters = RequestParameters(
            query=ImmutableMultiDict({k: v for k, v in query.items() if k not in omit}),
            header=Headers(dict(request.headers)),
        )

    @property
    def host_url(self) -> str:
        return f"{self._request.url.scheme}://{self._request.url.netloc.decode()}"

    @property
    def path(self) -> str:
        return self._request.url.path

    @property
    def method(self) -> str:
        return self._request.method.lower()

    @property
    def body(self) -> bytes | None:
        return self._body

    @property
    def content_type(self) -> str:
        return self._request.headers.get("Content-Type", "")


class _Response:
    """An httpx2 response in the shape of openapi-core's `Response` protocol."""

    def __init__(self, response: httpx2.Response) -> None:
        self._response: httpx2.Response = response

    @property
    def status_code(self) -> int:
        return self._response.status_code

    @property
    def headers(self) -> Headers:
        return Headers(dict(self._response.headers))

    @property
    def content_type(self) -> str:
        return self._response.headers.get("Content-Type", "")

    @property
    def data(self) -> bytes | None:
        return self._response.content or None


def _fail(request: httpx2.Request, what: str, errors: list[Exception]) -> SchemaViolationError:
    details = "; ".join(f"{error!r} caused by {error.__cause__!r}" for error in errors)
    return SchemaViolationError(f"{request.method} {request.url.path}: {what}: {details}")


def _template(request: httpx2.Request) -> str:
    url = str(request.url.copy_with(query=None))
    found = APICallPathFinder(_OPENAPI.spec).find(request.method.lower(), url)
    return cast("TemplateResult", found.path_result).pattern


def _undeclared_query_parameters(request: httpx2.Request) -> set[str]:
    template = _template(request)
    path_item = _PATHS[template]
    operation = cast("Json", path_item[request.method.lower()])
    declared = cast("list[Json]", path_item.get("parameters", [])) + cast(
        "list[Json]", operation.get("parameters", [])
    )
    allowed = {str(p["name"]) for p in declared if p["in"] == "query"}
    allowed |= UNDECLARED_QUERY_PARAMETERS.get((request.method, template), {}).keys()
    return {name for name, _ in request.url.params.multi_items()} - allowed


def _json_or_none(message: httpx2.Request | httpx2.Response) -> object:
    try:
        return cast("object", json.loads(message.content))
    except ValueError:
        return None


def _is_drf_error(body: object) -> bool:
    """True for a DRF error body: strings nested in objects and arrays."""
    if isinstance(body, str):
        return True
    if isinstance(body, list):
        return all(_is_drf_error(item) for item in cast("list[object]", body))
    if isinstance(body, dict):
        return all(_is_drf_error(item) for item in cast("Json", body).values())
    return False


def _narrowed(request: httpx2.Request) -> bytes | None:
    """The body of a request listed in `NARROW_VALUE_REQUESTS` with its values made strings."""
    try:
        listed = (request.method, _template(request)) in NARROW_VALUE_REQUESTS
    except PathError:  # no such operation: the schema check reports it
        return None
    if not listed or not request.content:
        return None
    body = _json_or_none(request)
    if not isinstance(body, dict):
        return None
    fields = cast("Json", body).get("custom_fields")
    if isinstance(fields, list):
        for item in cast("list[object]", fields):
            if isinstance(item, dict) and "value" in item:
                value = cast("Json", item)["value"]
                if isinstance(value, bool | list):
                    cast("Json", item)["value"] = "value"
    return json.dumps(body).encode()


def _field_problems(name: str, part: MIMEPart, kind: Json) -> list[str]:
    """What is wrong with one part of a form, against its property of the form schema."""
    is_file = part.get_filename() is not None
    problems = ["document is not a file part"] if name == "document" and not is_file else []
    text = "" if is_file else cast("str", part.get_content())
    if not is_file and len(text) < cast("int", kind.get("minLength", 0)):
        problems.append(f"{name} is shorter than {kind['minLength']}")
    if not is_file and len(text) > cast("int", kind.get("maxLength", len(text))):
        problems.append(f"{name} is longer than {kind['maxLength']}")
    if name == "custom_fields":  # untyped in the schema; Paperless parses it as JSON
        try:
            _ = cast("object", json.loads(text))
        except ValueError:
            problems.append("custom_fields is not valid JSON")
    items = cast("Json", kind.get("items", kind))
    try:
        if items.get("type") == "integer":
            number = int(text)
            low, high = items.get("minimum", number), items.get("maximum", number)
            if not low <= number <= high:  # pyright: ignore[reportOperatorIssue] -- JSON numbers
                problems.append(f"{name} is out of range")
        if kind.get("format") == "date-time":
            _ = datetime.fromisoformat(text)
    except ValueError:
        problems.append(f"{name}={text!r} is not valid for its type")
    return problems


def _form_errors(request: httpx2.Request, template: str) -> list[str]:
    """What is wrong with the fields of a multipart request, against its form schema."""
    operation = cast("Json", _PATHS[template][request.method.lower()])
    body = cast("Json", cast("Json", operation["requestBody"])["content"])
    reference = str(cast("Json", cast("Json", body["multipart/form-data"])["schema"])["$ref"])
    schema = _SCHEMAS[reference.rsplit("/", 1)[-1]]
    properties = cast("dict[str, Json]", schema["properties"])
    problems: list[str] = []
    header = f"Content-Type: {request.headers.get('Content-Type', '')}\r\n\r\n".encode()
    message = BytesParser(policy=default).parsebytes(header + request.content)
    if not message.is_multipart():
        return ["the body is not multipart/form-data"]
    sent = [
        (str(p.get_param("name", header="content-disposition")), p) for p in message.iter_parts()
    ]
    names = [name for name, _ in sent]
    if "Authorization" not in request.headers:
        problems.append("no credentials")
    problems += [f"undeclared field {name!r}" for name in names if name not in properties]
    problems += [
        f"missing field {name!r}"
        for name in cast("list[str]", schema.get("required", []))
        if name not in names
    ]
    for name, part in sent:
        problems += _field_problems(name, part, properties.get(name, {}))
    return problems


def check_request(request: httpx2.Request) -> None:
    """Raise `SchemaViolationError` unless the request matches an operation of the schema."""
    try:
        template = _template(request)
    except PathError:  # no such operation: openapi-core reports it below
        template = ""
    if (request.method, template) in FORM_REQUESTS:
        if problems := _form_errors(request, template):
            where = f"{request.method} {request.url.path}: form does not match the schema"
            message = f"{where}: {'; '.join(problems)}"
            raise SchemaViolationError(message)
        return
    mistyped = MISTYPED_QUERY_PARAMETERS.get((request.method, template), {}).keys()
    errors = list(
        _OPENAPI.iter_request_errors(_Request(request, _narrowed(request), omit=mistyped))
    )
    if errors:
        raise _fail(request, "request does not match the schema", errors)
    if undeclared := _undeclared_query_parameters(request):
        message = f"{request.method} {request.url.path}: undeclared query parameters"
        message += f" {sorted(undeclared)}"
        raise SchemaViolationError(message)


def _check_file_response(request: httpx2.Request, response: httpx2.Response) -> None:
    """Raise `SchemaViolationError` unless the response looks like a file Paperless sends."""
    content_type = response.headers.get("Content-Type", "")
    disposition = response.headers.get("Content-Disposition", "")
    problems = [
        problem
        for problem, found in (
            ("no content type", not content_type),
            ("a JSON content type", content_type.lower().startswith("application/json")),
            (
                "no inline or attachment Content-Disposition",
                not re.match(r"(inline|attachment)\b", disposition),
            ),
            ("an empty body", not response.content),
        )
        if found
    ]
    if problems:
        message = f"{request.method} {request.url.path}: file response with {', '.join(problems)}"
        raise SchemaViolationError(message)


def _with_full_perms(
    request: httpx2.Request, template: str, response: httpx2.Response
) -> httpx2.Response:
    """The response of `FULL_PERMS_RESPONSES` to a `full_perms=true` request, completed.

    With ``full_perms=true`` 3.5.1 answers the grants in `permissions` and leaves out
    `user_can_change`, which the schema requires of every object (PLMCP-28); it is filled in so
    that the rest of the body is still checked.
    """
    listed = (request.method, template, response.status_code) in FULL_PERMS_RESPONSES
    body = _json_or_none(response)
    if not listed or request.url.params.get("full_perms") != "true" or not isinstance(body, dict):
        return response
    objects = cast("Json", body)
    rows = objects.get("results")
    for row in cast("list[Json]", rows) if isinstance(rows, list) else [objects]:
        _ = row.setdefault("user_can_change", True)
    return httpx2.Response(
        response.status_code, json=body, headers={"Content-Type": "application/json"}
    )


def _with_omitted_properties(
    request: httpx2.Request, template: str, response: httpx2.Response
) -> httpx2.Response:
    """The response with the properties of `OMITTED_RESPONSE_PROPERTIES` filled in."""
    listed = OMITTED_RESPONSE_PROPERTIES.get((request.method, template, response.status_code))
    body = _json_or_none(response)
    if listed is None or not isinstance(body, dict):
        return response
    name = listed[0]
    objects = cast("Json", body)
    rows = objects.get("results")
    for row in cast("list[Json]", rows) if isinstance(rows, list) else [objects]:
        _ = row.setdefault(name, {})
    return httpx2.Response(
        response.status_code, json=body, headers={"Content-Type": "application/json"}
    )


def _without_nulls(value: object, names: Collection[str]) -> object:
    """``value`` with every property of ``names`` that is null dropped, at any depth."""
    if isinstance(value, dict):
        return {
            k: _without_nulls(v, names)
            for k, v in cast("Json", value).items()
            if not (k in names and v is None)
        }
    if isinstance(value, list):
        return [_without_nulls(v, names) for v in cast("list[object]", value)]
    return value


def _with_nulls_dropped(
    request: httpx2.Request, template: str, response: httpx2.Response
) -> httpx2.Response:
    """The response without the nulls of `NULL_OBJECT_PROPERTIES`."""
    listed = NULL_OBJECT_PROPERTIES.get((request.method, template, response.status_code))
    body = _json_or_none(response)
    if listed is None or body is None:
        return response
    return httpx2.Response(
        response.status_code,
        json=_without_nulls(body, listed[0]),
        headers={"Content-Type": "application/json"},
    )


def check_response(request: httpx2.Request, response: httpx2.Response) -> None:
    """Raise `SchemaViolationError` unless the response is one the schema allows for the request."""
    template = _template(request)
    if (request.method, template) in FILE_RESPONSES and response.status_code == HTTPStatus.OK:
        _check_file_response(request, response)
        return
    if (request.method, template, response.status_code) in WRONG_RESPONSE_SCHEMAS:
        return
    empty = (request.method, template, response.status_code) in EMPTY_RESPONSES
    if empty and not response.content:
        return
    operation = cast("Json", _PATHS[template][request.method.lower()])
    documented = str(response.status_code) in cast("Json", operation["responses"])
    if not documented and response.status_code in UNCHECKED_STATUSES:
        return
    if not documented and response.status_code in DRF_ERROR_STATUSES:
        if not _is_drf_error(_json_or_none(response)):
            message = f"{request.method} {request.url.path}: not a DRF error body: {response.text}"
            raise SchemaViolationError(message)
        return
    response = _with_omitted_properties(request, template, response)
    response = _with_full_perms(request, template, response)
    response = _with_nulls_dropped(request, template, response)
    errors = list(_OPENAPI.iter_response_errors(_Request(request), _Response(response)))
    if errors:
        raise _fail(request, f"{response.status_code} response does not match the schema", errors)


def operation_of(request: httpx2.Request) -> Operation | None:
    """The operation of the schema a request is for, or None for a path the schema lacks."""
    try:
        return (request.method, _template(request))
    except PathError:  # a raw read of a made-up path
        return None


def _note(request: httpx2.Request) -> None:
    """Record the request for the coverage table."""
    if (operation := operation_of(request)) is not None:
        record(request, operation)


def _keep(request: httpx2.Request, response: httpx2.Response) -> None:
    """Keep the fullest good answer per operation, for the replay of the tools' calls."""
    operation = operation_of(request)
    if operation is None or response.status_code >= HTTPStatus.MULTIPLE_CHOICES:
        return
    with contextlib.suppress(httpx2.ResponseNotRead):  # a streamed answer is no model
        # Another adapter may read the same operation without full_perms.
        response = _with_full_perms(request, operation[1], response)
        kept = RESPONSES.get(operation)
        if kept is None or len(response.content) > len(
            kept[2]
        ):  # the fullest one is the best model
            skip = {"content-length", "content-encoding", "transfer-encoding"}
            headers = {k: v for k, v in response.headers.items() if k.lower() not in skip}
            RESPONSES[operation] = (response.status_code, headers, response.content)


class SchemaGuardedTransport(httpx2.MockTransport):
    """A MockTransport that passes only schema-conforming requests and responses.

    The handler may raise an httpx2 transport error instead of answering, to simulate the network.
    """

    def __init__(self, handler: Handler) -> None:
        """Wrap `handler` in the request and response checks."""
        super().__init__(self._guarded)
        self._handler: Handler = handler

    def _guarded(self, request: httpx2.Request) -> httpx2.Response:
        check_request(request)
        _note(request)
        response = self._handler(request)
        check_response(request, response)
        _keep(request, response)
        return response


class RecordingTransport(httpx2.MockTransport):
    """A MockTransport for streamed requests: it records them for the coverage, checks nothing.

    The guard reads whole bodies, so a streamed download or upload cannot pass through it; its
    path and fields are still matched with the schema's operations when recorded.
    """

    def __init__(self, handler: Handler) -> None:
        """Wrap `handler` in the recording."""
        super().__init__(self._recorded)
        self._handler: Handler = handler

    def _recorded(self, request: httpx2.Request) -> httpx2.Response:
        _note(request)
        response = self._handler(request)
        _keep(request, response)
        return response
