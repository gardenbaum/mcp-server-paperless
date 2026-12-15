"""PaperlessOcrReader and PaperlessOcrWriter on the paperless-ngx 3.6.1 wire format."""

import json
from typing import TYPE_CHECKING, cast

import httpx2
import pytest

from mcp_server_paperless.domain.errors import NotFound, PaperlessMcpError, PermissionDenied
from mcp_server_paperless.domain.ocr import (
    OcrTemplate,
    OcrZone,
    TemplateValues,
    ZoneOcrStart,
    ZoneTest,
)
from mcp_server_paperless.paperless.ocr import PaperlessOcrReader, PaperlessOcrWriter
from mcp_server_paperless.paperless.pagination import MAX_ITEMS

if TYPE_CHECKING:
    from adapter.conftest import ClientFactory

pytestmark = pytest.mark.anyio

type Json = dict[str, object]

ZONE_WIRE: Json = {
    "id": 7,
    "name": "Total",
    "target": "custom_field",
    "custom_field": 3,
    "page": -1,
    "x": 10,
    "y": 20,
    "width": 300,
    "height": 40,
    "ocr_language": "deu+eng",
    "transform": "numeric",
    "date_format": "",
    "order": 1,
    "zone_source_width": None,
    "zone_source_height": None,
    "validation_regex": r"\d+",
}
TITLE_WIRE: Json = {
    **ZONE_WIRE,
    "id": 6,
    "name": "Vendor",
    "target": "title",
    "custom_field": None,
    "page": None,
    "transform": "strip",
    "order": 0,
    "zone_source_width": 1000,
    "zone_source_height": 1400,
    "validation_regex": "",
}
WIRE: Json = {
    "id": 2,
    "name": "Invoices",
    "match": "invoice",
    "matching_algorithm": 1,
    "is_insensitive": True,
    "source_width": 1240,
    "source_height": 1754,
    "sample_document": 5,
    "enabled": True,
    "combine_formats": {"title": "{Vendor}"},
    "created": "2026-12-15T10:00:00Z",
    "updated": "2026-12-15T10:00:00Z",
    "zones": [ZONE_WIRE, TITLE_WIRE],
    "owner": 1,
    "user_can_change": True,
}
TOTAL = OcrZone(
    id=7,
    name="Total",
    target="custom_field",
    custom_field=3,
    page=-1,
    x=10,
    y=20,
    width=300,
    height=40,
    ocr_language="deu+eng",
    transform="numeric",
    validation_regex=r"\d+",
)
VENDOR = OcrZone(
    id=6,
    name="Vendor",
    target="title",
    x=10,
    y=20,
    width=300,
    height=40,
    ocr_language="deu+eng",
    transform="strip",
    source_width=1000,
    source_height=1400,
)
TEMPLATE = OcrTemplate(
    id=2,
    name="Invoices",
    match="invoice",
    matching_algorithm="any",
    is_insensitive=True,
    source_width=1240,
    source_height=1754,
    sample_document=5,
    enabled=True,
    combine_formats={"title": "{Vendor}"},
    zones=(VENDOR, TOTAL),
    owner=1,
    user_can_change=True,
)


class Recording:
    """Answers each request with the next scripted response and records method, path, body."""

    def __init__(self, *answers: httpx2.Response) -> None:
        self.answers: list[httpx2.Response] = list(answers)
        self.sent: list[tuple[str, str, Json | None, dict[str, str]]] = []

    def __call__(self, request: httpx2.Request) -> httpx2.Response:
        body = cast("Json", json.loads(request.content)) if request.content else None
        self.sent.append((request.method, request.url.path, body, dict(request.url.params)))
        return self.answers.pop(0)


def page(*rows: Json, next_link: str | None = None, count: int | None = None) -> httpx2.Response:
    body = {
        "count": len(rows) if count is None else count,
        "next": next_link,
        "previous": None,
        "results": list(rows),
    }
    return httpx2.Response(200, json=body)


def missing() -> httpx2.Response:
    return httpx2.Response(404, json={"detail": "No OcrTemplate matches the given query."})


async def test_the_templates_are_listed_with_their_zones_in_order(
    make_client: ClientFactory,
) -> None:
    server = Recording(page(WIRE))

    found = await PaperlessOcrReader(make_client(server)).list_ocr_templates()

    assert found == (TEMPLATE,)
    [(method, path, _, params)] = server.sent
    assert (method, path) == ("GET", "/api/ocr_templates/")
    assert params == {"page": "1", "page_size": "100"}


async def test_more_templates_than_can_be_read_are_an_error(make_client: ClientFactory) -> None:
    server = Recording(page(WIRE, count=MAX_ITEMS + 1))

    with pytest.raises(PaperlessMcpError, match=f"more than {MAX_ITEMS} OCR templates"):
        _ = await PaperlessOcrReader(make_client(server)).list_ocr_templates()


async def test_a_template_without_optional_values_reads_with_defaults(
    make_client: ClientFactory,
) -> None:
    row: Json = {
        "id": 3,
        "name": "Bare",
        "source_width": 10,
        "source_height": 10,
        "created": "2026-12-15T10:00:00Z",
        "updated": "2026-12-15T10:00:00Z",
        "user_can_change": False,
        "matching_algorithm": 0,
    }
    server = Recording(httpx2.Response(200, json=row))

    found = await PaperlessOcrReader(make_client(server)).get_ocr_template(3)

    assert found.zones == ()
    assert (found.matching_algorithm, found.enabled, found.combine_formats) == ("none", True, {})
    assert (found.owner, found.sample_document, found.user_can_change) == (None, None, False)
    assert server.sent[0][:2] == ("GET", "/api/ocr_templates/3/")


async def test_an_unknown_template_is_not_found(make_client: ClientFactory) -> None:
    reader = PaperlessOcrReader(make_client(Recording(missing())))

    with pytest.raises(NotFound, match="No OCR template 9 exists") as raised:
        _ = await reader.get_ocr_template(9)

    assert raised.value.hint is not None
    assert "list_ocr_templates" in raised.value.hint


async def test_a_template_is_created_with_its_zones_in_order(make_client: ClientFactory) -> None:
    server = Recording(httpx2.Response(201, json=WIRE))
    values = TemplateValues(
        name="Invoices",
        match="invoice",
        matching_algorithm="any",
        is_insensitive=True,
        source_width=1240,
        source_height=1754,
        sample_document=5,
        enabled=True,
        combine_formats={"title": "{Vendor}"},
        zones=(VENDOR, TOTAL),
    )

    made = await PaperlessOcrWriter(make_client(server)).create_ocr_template(values)

    assert made == TEMPLATE
    [(method, path, body, _)] = server.sent
    assert (method, path) == ("POST", "/api/ocr_templates/")
    assert body is not None
    zones = cast("list[Json]", body.pop("zones"))
    assert body == {
        "name": "Invoices",
        "match": "invoice",
        "matching_algorithm": 1,
        "is_insensitive": True,
        "source_width": 1240,
        "source_height": 1754,
        "sample_document": 5,
        "enabled": True,
        "combine_formats": {"title": "{Vendor}"},
    }
    assert [zone["order"] for zone in zones] == [0, 1]
    assert zones[0] == {
        "name": "Vendor",
        "target": "title",
        "custom_field": None,
        "page": None,
        "x": 10,
        "y": 20,
        "width": 300,
        "height": 40,
        "ocr_language": "deu+eng",
        "transform": "strip",
        "date_format": "",
        "validation_regex": "",
        "order": 0,
        "zone_source_width": 1000,
        "zone_source_height": 1400,
    }
    assert "zone_source_width" not in zones[1]


async def test_an_update_sends_only_what_it_sets(make_client: ClientFactory) -> None:
    server = Recording(httpx2.Response(200, json=WIRE))

    _ = await PaperlessOcrWriter(make_client(server)).update_ocr_template(
        2, TemplateValues(enabled=False, matching_algorithm="regex")
    )

    [(method, path, body, _)] = server.sent
    assert (method, path, body) == (
        "PATCH",
        "/api/ocr_templates/2/",
        {"enabled": False, "matching_algorithm": 4},
    )


async def test_an_update_of_an_unknown_template_is_not_found(make_client: ClientFactory) -> None:
    writer = PaperlessOcrWriter(make_client(Recording(missing())))

    with pytest.raises(NotFound, match="No OCR template 9"):
        _ = await writer.update_ocr_template(9, TemplateValues(name="x"))


async def test_a_template_is_deleted(make_client: ClientFactory) -> None:
    server = Recording(httpx2.Response(204))

    await PaperlessOcrWriter(make_client(server)).delete_ocr_template(2)

    assert server.sent[0][:2] == ("DELETE", "/api/ocr_templates/2/")


async def test_deleting_an_unknown_template_is_not_found(make_client: ClientFactory) -> None:
    writer = PaperlessOcrWriter(make_client(Recording(missing())))

    with pytest.raises(NotFound, match="No OCR template 9"):
        await writer.delete_ocr_template(9)


async def test_a_zone_is_tested_without_target_or_order(make_client: ClientFactory) -> None:
    answer = {"raw_text": " 42 ", "value": "42", "regex": r"\d+", "regex_match": True}
    server = Recording(httpx2.Response(200, json=answer))
    zone = TOTAL.model_copy(update={"source_width": 1240, "source_height": 1754})

    tested = await PaperlessOcrReader(make_client(server)).test_ocr_zone(5, zone)

    assert tested == ZoneTest(raw_text=" 42 ", value="42", regex=r"\d+", regex_match=True)
    [(method, path, body, _)] = server.sent
    assert (method, path) == ("POST", "/api/ocr_templates/test-zone/")
    assert body is not None
    assert body["document"] == 5
    sent = cast("Json", body["zone"])
    assert not {"target", "custom_field", "order"} & sent.keys()
    assert (sent["zone_source_width"], sent["zone_source_height"]) == (1240, 1754)


async def test_a_zone_on_a_document_without_file_is_not_found(make_client: ClientFactory) -> None:
    answer = httpx2.Response(404, json={"error": "Document file not found"})
    reader = PaperlessOcrReader(make_client(Recording(answer)))

    with pytest.raises(NotFound, match="Document 5 does not exist"):
        _ = await reader.test_ocr_zone(5, TOTAL)


async def test_zone_ocr_on_one_document_uses_its_own_action(make_client: ClientFactory) -> None:
    server = Recording(httpx2.Response(200, json={"result": "OK", "task_id": "abc"}))

    started = await PaperlessOcrWriter(make_client(server)).run_zone_ocr([5], 2)

    assert started == ZoneOcrStart(task_id="abc")
    [(method, path, body, _)] = server.sent
    assert (method, path, body) == (
        "POST",
        "/api/documents/5/run-zone-ocr/",
        {"from_webui": False, "template": 2},
    )


async def test_zone_ocr_on_one_document_can_be_skipped(make_client: ClientFactory) -> None:
    answer = {"result": "skipped", "reason": "no_template"}
    server = Recording(httpx2.Response(200, json=answer))

    started = await PaperlessOcrWriter(make_client(server)).run_zone_ocr([5], None)

    assert started == ZoneOcrStart(task_id=None, skipped=True)
    assert server.sent[0][2] == {"from_webui": False}


async def test_zone_ocr_on_a_missing_document_is_not_found(make_client: ClientFactory) -> None:
    answer = httpx2.Response(404, json={"error": "Document file not found"})
    writer = PaperlessOcrWriter(make_client(Recording(answer)))

    with pytest.raises(NotFound, match="Document 5"):
        _ = await writer.run_zone_ocr([5], None)


async def test_zone_ocr_on_several_documents_queues_one_task(make_client: ClientFactory) -> None:
    server = Recording(httpx2.Response(200, json={"result": "OK", "task_id": "abc"}))

    started = await PaperlessOcrWriter(make_client(server)).run_zone_ocr([5, 6], None)

    assert started == ZoneOcrStart(task_id="abc")
    [(method, path, body, _)] = server.sent
    assert (method, path, body) == (
        "POST",
        "/api/documents/run_zone_ocr/",
        {"from_webui": False, "documents": [5, 6]},
    )


async def test_a_forbidden_run_is_denied(make_client: ClientFactory) -> None:
    writer = PaperlessOcrWriter(make_client(Recording(httpx2.Response(403, json={}))))

    with pytest.raises(PermissionDenied):
        _ = await writer.run_zone_ocr([5, 6], None)
