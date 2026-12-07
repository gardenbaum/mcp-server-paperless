"""PaperlessTrashReader and PaperlessTrashWriter on responses recorded from Paperless 3.4.2."""

import gzip
import json
import subprocess
import sys
import zlib
from compression import zstd
from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING, cast, override

import httpx2
import pytest
from fakes.paperless import FakePaperless, seeded

from adapter.conftest import streaming
from mcp_server_paperless.domain.errors import (
    AnswerCompressed,
    AnswerTooLarge,
    FeatureUnavailable,
    NotFound,
    PaperlessMcpError,
    PermissionDenied,
    UnexpectedAnswer,
    UpstreamUnreachable,
    Validation,
)
from mcp_server_paperless.domain.trash import TrashedDetail
from mcp_server_paperless.paperless.auth import StaticTokenProvider
from mcp_server_paperless.paperless.errors import AI_DISABLED_BODY, error_for_status
from mcp_server_paperless.paperless.trash import (
    SCAN_TIMEOUT,
    PaperlessTrashReader,
    PaperlessTrashWriter,
)
from mcp_server_paperless.paperless.unpacking import PIECE
from mcp_server_paperless.services.taxonomy import TaxonomyResolver
from mcp_server_paperless.services.trash_scan import TrashScan

if TYPE_CHECKING:
    from collections.abc import AsyncIterator

    from adapter.conftest import ClientFactory
    from mcp_server_paperless.domain.trash import TrashedRecord, TrashLookup, TrashPage

pytestmark = pytest.mark.anyio

type Json = dict[str, object]

# A deleted document, as GET /api/trash/ lists it (the full document, plus deleted_at).
DOCUMENT: Json = {
    "id": 3301,
    "correspondent": None,
    "document_type": None,
    "storage_path": None,
    "title": "plmcp27-probe-b",
    "content": "plmcp27-probe-b text",
    "tags": [3],
    "created": "2026-11-13",
    "created_date": "2026-11-13",
    "modified": "2026-11-13T14:26:54.634974Z",
    "added": "2026-11-13T14:26:54.576847Z",
    "deleted_at": "2026-11-13T14:26:55.220835Z",
    "archive_serial_number": None,
    "original_file_name": "plmcp27-probe-b.txt",
    "archived_file_name": None,
    "duplicate_documents": [],
    "owner": 2,
    "user_can_change": True,
    "is_shared_by_requester": False,
    "notes": [],
    "custom_fields": [],
    "page_count": None,
    "mime_type": "text/plain",
    "root_document": None,
    "versions": [
        {
            "id": 3301,
            "added": "2026-11-13T14:26:54.576847Z",
            "version_label": None,
            "checksum": "b5989a99fade41ed36af961e918ef43da955b8b08a4c8aa78430f2e6b7da43cb",
            "is_root": True,
        }
    ],
}
# A version deleted from document 3304: its entry carries the root's title and id.
VERSION: Json = {
    **DOCUMENT,
    "id": 3305,
    "title": "plmcp27-ver-root",
    "deleted_at": "2026-11-13T14:28:23.575758Z",
    "root_document": 3304,
    "versions": [
        {
            "id": 3304,
            "added": "2026-11-13T14:26:54.576847Z",
            "version_label": None,
            "checksum": "b5989a99fade41ed36af961e918ef43da955b8b08a4c8aa78430f2e6b7da43cb",
            "is_root": True,
        }
    ],
}


class Recorded:
    """Answers every request with one body and records method, path, query and JSON body."""

    def __init__(self, body: object, status: int = 200, *, html: bool = False) -> None:
        self.body: object = body
        self.status: int = status
        self.html: bool = html
        self.sent: list[tuple[str, str, dict[str, str], object]] = []

    def __call__(self, request: httpx2.Request) -> httpx2.Response:
        payload: object = json.loads(request.content) if request.content else None
        self.sent.append((request.method, request.url.path, dict(request.url.params), payload))
        if self.html:
            return httpx2.Response(
                self.status, text=str(self.body), headers={"Content-Type": "text/html"}
            )
        return httpx2.Response(self.status, json=self.body)


def listing(*rows: Json, count: int | None = None, after: str | None = None) -> Json:
    link = f"http://paperless.test/api/trash/?{after}" if after else None
    return {"count": len(rows) if count is None else count, "next": link, "previous": None,
            "results": list(rows)}  # fmt: skip


async def test_the_trash_is_listed_a_page_at_a_time(make_client: ClientFactory) -> None:
    server = Recorded(listing(DOCUMENT, VERSION, count=944, after="page=3&page_size=2"))

    page = await PaperlessTrashReader(make_client(server)).list_trash(
        page=2, page_size=2, max_bytes=10**6
    )

    assert server.sent == [("GET", "/api/trash/", {"page": "2", "page_size": "2"}, None)]
    assert (page.count, page.next_page) == (944, 3)
    first, second = page.entries
    assert (first.id, first.title, first.version_of) == (3301, "plmcp27-probe-b", None)
    assert first.deleted_at == datetime(2026, 11, 13, 14, 26, 55, 220835, tzinfo=UTC)
    assert (second.id, second.title, second.version_of) == (3305, "plmcp27-ver-root", 3304)


async def test_the_last_page_has_no_next_page(make_client: ClientFactory) -> None:
    server = Recorded(listing())

    page = await PaperlessTrashReader(make_client(server)).list_trash(
        page=1, page_size=25, max_bytes=10**6
    )

    assert (page.count, page.next_page, page.entries) == (0, None, ())


async def test_a_page_beyond_the_last_is_not_found_with_a_hint(make_client: ClientFactory) -> None:
    server = Recorded({"detail": "Invalid page."}, 404)

    with pytest.raises(NotFound) as raised:
        _ = await PaperlessTrashReader(make_client(server)).list_trash(
            page=9, page_size=25, max_bytes=10**6
        )

    assert raised.value.message == "Page 9 of the trash does not exist."
    assert (
        raised.value.hint == "List the trash with page=1; count and next_page tell how far it goes."
    )


async def test_listing_without_the_view_permission_is_denied(make_client: ClientFactory) -> None:
    server = Recorded({"detail": "You do not have permission to perform this action."}, 403)

    with pytest.raises(PermissionDenied):
        _ = await PaperlessTrashReader(make_client(server)).list_trash(
            page=1, page_size=25, max_bytes=10**6
        )


@pytest.mark.parametrize(
    ("method", "action"), [("restore_from_trash", "restore"), ("empty_trash", "empty")]
)
async def test_the_ids_are_posted_with_the_action(
    make_client: ClientFactory, method: str, action: str
) -> None:
    server = Recorded({"result": "OK", "doc_ids": [3300, 3301]})

    await getattr(PaperlessTrashWriter(make_client(server)), method)((3300, 3301))

    assert server.sent == [
        ("POST", "/api/trash/", {}, {"action": action, "documents": [3300, 3301]})
    ]


@pytest.mark.parametrize(
    ("method", "action"), [("restore_from_trash", "restore"), ("empty_trash", "empty")]
)
async def test_a_request_without_ids_is_refused_before_it_is_sent(
    make_client: ClientFactory, method: str, action: str
) -> None:
    # Paperless reads a missing list as "everything" (empty) or fails (restore): never send it.
    server = Recorded({"result": "OK", "doc_ids": []})

    with pytest.raises(Validation) as raised:
        await getattr(PaperlessTrashWriter(make_client(server)), method)(())

    assert raised.value.message == f"Name at least one trash entry to {action}."
    assert raised.value.hint == "Pass the ids from list_trash."
    assert server.sent == []


@pytest.mark.parametrize("method", ["restore_from_trash", "empty_trash"])
async def test_ids_that_are_not_in_the_trash_are_a_validation_error_with_a_hint(
    make_client: ClientFactory, method: str
) -> None:
    body = {"documents": ["Some documents in the list have not yet been deleted."]}
    server = Recorded(body, 400)

    with pytest.raises(Validation) as raised:
        await getattr(PaperlessTrashWriter(make_client(server)), method)((7,))

    assert raised.value.message == (
        "Paperless rejected the request: documents: Some documents in the list have not yet been "
        "deleted."
    )
    assert raised.value.hint == "Check the ids with list_trash; each must be in the trash."


async def test_restoring_a_version_of_a_trashed_document_names_the_document_to_restore(
    make_client: ClientFactory,
) -> None:
    body = {"documents": ["Restore the root document instead of one of its versions."]}
    server = Recorded(body, 400)

    with pytest.raises(Validation, match="Restore the root document instead"):
        await PaperlessTrashWriter(make_client(server)).restore_from_trash((3305,))


@pytest.mark.parametrize("method", ["restore_from_trash", "empty_trash"])
async def test_a_user_without_the_delete_permission_is_denied(
    make_client: ClientFactory, method: str
) -> None:
    server = Recorded({"detail": "You do not have permission to perform this action."}, 403)

    with pytest.raises(PermissionDenied) as raised:
        await getattr(PaperlessTrashWriter(make_client(server)), method)((7,))

    assert raised.value.message == "The Paperless user may not restore or empty these entries."
    assert raised.value.hint == (
        "It needs the permission to delete documents and must own every document (or it must "
        "have no owner)."
    )


async def test_a_document_of_someone_else_is_denied_as_an_html_403(
    make_client: ClientFactory,
) -> None:
    # TrashView answers HttpResponseForbidden('Insufficient permissions'), text/html.
    server = Recorded("Insufficient permissions", 403, html=True)

    with pytest.raises(PermissionDenied, match="may not restore or empty"):
        await PaperlessTrashWriter(make_client(server)).empty_trash((7,))


async def test_the_writer_is_not_retried(make_client: ClientFactory) -> None:
    server = Recorded("Server Error", 503, html=True)

    with pytest.raises(Exception, match="temporarily unavailable"):
        await PaperlessTrashWriter(make_client(server)).empty_trash((7,))

    assert len(server.sent) == 1


# --- the whole trash in one request ---------------------------------------------------------------


class Chunks(httpx2.AsyncByteStream):
    """A body that comes in pieces and remembers how many were asked for."""

    def __init__(self, *pieces: bytes) -> None:
        self.pieces: tuple[bytes, ...] = pieces
        self.sent: int = 0

    @override
    async def __aiter__(self) -> AsyncIterator[bytes]:
        for piece in self.pieces:
            self.sent += 1
            yield piece


def body(*rows: Json) -> bytes:
    return json.dumps(listing(*rows)).encode()


async def read(
    response: httpx2.Response, max_bytes: int = 100_000
) -> tuple[TrashPage, httpx2.Request]:
    asked: list[httpx2.Request] = []

    def answer(request: httpx2.Request) -> httpx2.Response:
        asked.append(request)
        return response

    client, _ = streaming(answer)
    page = await PaperlessTrashReader(client).read_trash(entries=500, max_bytes=max_bytes)
    return page, asked[0]


async def test_the_trash_is_read_at_once_and_uncompressed() -> None:
    page, request = await read(httpx2.Response(200, stream=Chunks(body(DOCUMENT, VERSION))))

    assert dict(request.url.params) == {"page": "1", "page_size": "500"}
    assert request.headers["Accept-Encoding"] == "identity"
    assert [(e.id, e.version_of, e.checksum is None) for e in page.entries] == [
        (3301, None, False),
        (3305, 3304, True),
    ]
    assert (page.count, page.next_page) == (2, None)


@pytest.mark.parametrize("length", [None, "10", "999999"])
async def test_the_byte_limit_is_enforced_while_reading_whatever_the_length_says(
    length: str | None,
) -> None:
    stream = Chunks(*[b"x" * 100] * 50)
    headers = {} if length is None else {"Content-Length": length}

    with pytest.raises(AnswerTooLarge):
        _ = await read(httpx2.Response(200, headers=headers, stream=stream), max_bytes=250)

    assert stream.sent == 3


async def test_a_body_of_exactly_the_limit_is_read() -> None:
    whole = body(DOCUMENT)

    page, _ = await read(httpx2.Response(200, stream=Chunks(whole)), max_bytes=len(whole))

    assert len(page.entries) == 1


@pytest.mark.parametrize("encoding", ["gzip", "GZIP", "zstd", "br", "x-unknown", "identity, gzip"])
async def test_a_compressed_body_is_refused_unread(encoding: str) -> None:
    """One small piece could unpack to any size before the limit is looked at."""
    stream = Chunks(b"anything")
    response = httpx2.Response(200, headers={"Content-Encoding": encoding}, stream=stream)

    with pytest.raises(AnswerCompressed) as raised:
        _ = await read(response)

    assert raised.value.message == (
        "The answer to GET /api/trash/ was compressed although that was not asked for."
    )
    assert raised.value.hint == (
        "Check the proxy between this server and Paperless: it must honour Accept-Encoding: "
        "identity."
    )
    assert stream.sent == 0


@pytest.mark.parametrize("encoding", ["", "  ", "identity", "Identity"])
async def test_an_answer_that_is_not_compressed_is_read(encoding: str) -> None:
    headers = {"Content-Encoding": encoding}

    page, _ = await read(httpx2.Response(200, headers=headers, stream=Chunks(body(DOCUMENT))))

    assert len(page.entries) == 1


@pytest.mark.parametrize("cut", [b"", b"{", body(DOCUMENT)[:-5], b"[]"])
async def test_a_short_or_odd_body_is_an_error(cut: bytes) -> None:
    with pytest.raises(PaperlessMcpError, match="unexpected response"):
        _ = await read(httpx2.Response(200, stream=Chunks(cut)))


async def test_a_user_who_may_not_list_the_trash_is_told_so() -> None:
    with pytest.raises(PermissionDenied):
        _ = await read(httpx2.Response(403, json={"detail": "no"}))


class Broken(Chunks):
    """A body whose connection breaks after the first piece."""

    @override
    async def __aiter__(self) -> AsyncIterator[bytes]:
        async for piece in super().__aiter__():
            yield piece
        message = "connection lost"
        raise httpx2.ReadError(message)


async def test_a_connection_that_breaks_while_reading_is_an_outage() -> None:
    with pytest.raises(UpstreamUnreachable):
        _ = await read(httpx2.Response(200, stream=Broken(b"{")))


async def find(response: httpx2.Response, ids: list[int]) -> dict[int, TrashedRecord]:
    def answer(request: httpx2.Request) -> httpx2.Response:
        assert request.url.path == "/api/trash/"
        assert dict(request.url.params) == {"page": "1", "page_size": "500"}
        assert request.headers["Accept-Encoding"] == "identity"
        return response

    client, _ = streaming(answer)
    return await PaperlessTrashReader(client).find_in_trash(ids, entries=500, max_bytes=64 * 1024)


async def test_found_documents_come_with_their_facts_and_versions_are_left_out() -> None:
    other = {**DOCUMENT, "id": 3302}
    stream = Chunks(body(DOCUMENT, VERSION, other))

    found = await find(httpx2.Response(200, stream=stream), [3301, 3305, 9])

    assert found.keys() == {3301}
    entry = found[3301]
    assert (entry.title, entry.tags, entry.owner, entry.mime_type, entry.checksum) == (
        "plmcp27-probe-b",
        (3,),
        2,
        "text/plain",
        "b5989a99fade41ed36af961e918ef43da955b8b08a4c8aa78430f2e6b7da43cb",
    )
    assert entry.original_file_name == "plmcp27-probe-b.txt"


# --- one entry whole ------------------------------------------------------------------------------

FULL: Json = {
    **DOCUMENT,
    "correspondent": 4,
    "document_type": 5,
    "storage_path": 6,
    "archive_serial_number": 7,
    "archived_file_name": "2026/plmcp78.pdf",
    "page_count": 3,
    "notes": [
        {
            "id": 8,
            "note": "a note",
            "format": "markdown",
            "created": "2026-11-13T14:26:54Z",
            "user": {"id": 2, "username": "admin", "first_name": "", "last_name": ""},
        },
        {"id": 9, "note": "nobody's", "format": "plain", "created": None, "user": None},
    ],
    "custom_fields": [{"field": 10, "value": "opt"}],
    "duplicate_documents": [{"id": 11, "title": "copy", "deleted_at": None}],
}


async def look_up(response: httpx2.Response, wanted: int) -> tuple[TrashLookup, httpx2.Request]:
    asked: list[httpx2.Request] = []

    def answer(request: httpx2.Request) -> httpx2.Response:
        asked.append(request)
        return response

    client, _ = streaming(answer)
    found = await PaperlessTrashReader(client).look_up_in_trash(
        wanted, page=2, page_size=50, max_bytes=100_000
    )
    return found, asked[0]


async def test_an_entry_is_looked_up_with_every_field_in_one_bounded_request() -> None:
    page = listing(VERSION, FULL, after="page=3&page_size=50")

    found, request = await look_up(
        httpx2.Response(200, stream=Chunks(json.dumps(page).encode())), 3301
    )

    assert dict(request.url.params) == {"page": "2", "page_size": "50"}
    assert request.headers["Accept-Encoding"] == "identity"
    timeouts = cast("dict[str, float]", request.extensions["timeout"])
    assert timeouts["read"] == SCAN_TIMEOUT
    assert found.next_page == 3
    entry = found.entry
    assert entry
    assert (entry.correspondent, entry.document_type, entry.storage_path) == (4, 5, 6)
    assert (entry.archive_serial_number, entry.page_count, entry.notes_count) == (7, 3, 2)
    assert entry.archived_file_name == "2026/plmcp78.pdf"
    assert entry.created_date.isoformat() == "2026-11-13"
    assert (entry.user_can_change, entry.is_shared_by_requester) == (True, False)
    assert [(n.id, n.note, n.format, n.user) for n in entry.notes] == [
        (8, "a note", "markdown", "admin"),
        (9, "nobody's", "plain", None),
    ]
    assert [(v.field, v.value) for v in entry.custom_fields] == [(10, "opt")]
    assert [(d.id, d.title) for d in entry.duplicate_documents] == [(11, "copy")]
    assert [(v.id, v.is_root) for v in entry.versions] == [(3301, True)]
    assert (entry.version_of, entry.content) == (None, "plmcp27-probe-b text")


async def test_an_entry_that_is_not_on_the_page_is_none() -> None:
    found, _ = await look_up(httpx2.Response(200, stream=Chunks(body(DOCUMENT))), 9)

    assert (found.entry, found.next_page) == (None, None)


async def test_a_lookup_beyond_the_last_page_is_not_found() -> None:
    with pytest.raises(NotFound, match="Page 2 of the trash does not exist"):
        _ = await look_up(httpx2.Response(404, json={"detail": "Invalid page."}), 9)


async def test_every_field_the_api_documents_is_read() -> None:
    """Of a document, as 3.5.1 describes it; `permissions` is only sent with `full_perms`."""
    path = Path(__file__).parents[2] / "docs" / "vendor" / "paperless" / "openapi.json"
    schema = cast("dict[str, dict[str, dict[str, Json]]]", json.loads(path.read_text("utf-8")))
    document = schema["components"]["schemas"]["Document"]
    documented = set(cast("Json", document["properties"])) - {"permissions"}

    read = set(TrashedDetail.model_fields)

    assert documented - {"root_document"} <= read
    assert "version_of" in read


async def test_the_list_tells_what_chooses_an_entry(make_client: ClientFactory) -> None:
    server = Recorded(listing(FULL, VERSION))

    page = await PaperlessTrashReader(make_client(server)).list_trash(
        page=1, page_size=25, max_bytes=10**6
    )

    first, second = page.entries
    assert (first.document_type, first.owner, first.mime_type) == (5, 2, "text/plain")
    assert (first.created.isoformat(), first.has_archive) == ("2026-11-13", True)
    assert second.has_archive is False


async def test_other_rows_than_the_wanted_one_are_not_kept_and_not_even_complete() -> None:
    """They carry the whole text of other documents."""
    odd: Json = {"id": 1, "content": "x"}

    found, _ = await look_up(httpx2.Response(200, stream=Chunks(body(odd, FULL))), 3301)

    assert found.entry
    assert found.entry.id == 3301


@pytest.mark.parametrize("encoding", ["gzip", "deflate", "br", "zstd"])
async def test_a_compressed_row_is_refused_unread_also_for_the_grants(encoding: str) -> None:
    """A small body could unpack to any size, and the rows carry whole texts."""
    streams: list[Chunks] = []

    def answer(request: httpx2.Request) -> httpx2.Response:
        assert request.headers["Accept-Encoding"] == "identity"
        streams.append(Chunks(gzip.compress(b"x" * 1_000_000)))
        headers = {"Content-Encoding": encoding}
        return httpx2.Response(200, headers=headers, stream=streams[-1])

    client, _ = streaming(answer)
    reader = PaperlessTrashReader(client)
    for read_one in (reader.look_up_in_trash, reader.get_trash_permissions):
        with pytest.raises(AnswerCompressed) as raised:
            _ = await read_one(3301, page=1, page_size=100, max_bytes=100_000)
        assert "proxy between this server and Paperless" in (raised.value.hint or "")
    assert [stream.sent for stream in streams] == [0, 0]


async def test_a_wanted_row_that_is_not_what_it_should_be_is_an_error() -> None:
    with pytest.raises(PaperlessMcpError, match="unexpected response"):
        _ = await look_up(httpx2.Response(200, stream=Chunks(body({"id": 3301}))), 3301)


async def test_the_grants_of_an_entry_are_read_with_full_perms() -> None:
    granted: Json = {
        "id": 3301,
        "permissions": {
            "view": {"users": [3, 4], "groups": [5]},
            "change": {"users": [4], "groups": []},
        },
    }
    asked: list[httpx2.Request] = []

    def answer(request: httpx2.Request) -> httpx2.Response:
        asked.append(request)
        return httpx2.Response(200, stream=Chunks(body({"id": 1}, granted)))

    client, _ = streaming(answer)
    reader = PaperlessTrashReader(client)
    found = await reader.get_trash_permissions(3301, page=2, page_size=50, max_bytes=9_999)
    absent = await reader.get_trash_permissions(9, page=2, page_size=50, max_bytes=9_999)

    assert dict(asked[0].url.params) == {"page": "2", "page_size": "50", "full_perms": "true"}
    assert found
    assert (found.view_users, found.view_groups) == ((3, 4), (5,))
    assert (found.change_users, found.change_groups) == ((4,), ())
    assert absent is None


# --- a page of the list: bounded, and compressed answers are unpacked (decision-77) ---------------


async def list_page(
    response: httpx2.Response, max_bytes: int = 100_000
) -> tuple[TrashPage, httpx2.Request]:
    asked: list[httpx2.Request] = []

    def answer(request: httpx2.Request) -> httpx2.Response:
        asked.append(request)
        return response

    client, _ = streaming(answer)
    page = await PaperlessTrashReader(client).list_trash(page=1, page_size=100, max_bytes=max_bytes)
    return page, asked[0]


def packed(encoding: str, data: bytes) -> bytes:
    raw = zlib.compressobj(wbits=-zlib.MAX_WBITS)
    return {
        "identity": data,
        "gzip": gzip.compress(data),
        "GZIP": gzip.compress(data),
        "deflate": zlib.compress(data),
        "Deflate": raw.compress(data) + raw.flush(),
    }[encoding]


ENCODINGS = ["identity", "gzip", "GZIP", "deflate", "Deflate"]


@pytest.mark.parametrize("encoding", ENCODINGS)
async def test_a_page_is_read_up_to_the_limit_of_what_it_unpacks_to(encoding: str) -> None:
    whole = body(DOCUMENT, VERSION)

    def answer() -> httpx2.Response:
        stream = Chunks(packed(encoding, whole))
        return httpx2.Response(200, headers={"Content-Encoding": encoding}, stream=stream)

    page, request = await list_page(answer(), max_bytes=len(whole))

    assert [e.id for e in page.entries] == [3301, 3305]
    assert request.headers["Accept-Encoding"] == "gzip, deflate"  # what is unpacked
    with pytest.raises(AnswerTooLarge):
        _ = await list_page(answer(), max_bytes=len(whole) - 1)


async def test_a_page_stops_at_the_limit_while_it_is_read() -> None:
    stream = Chunks(*[b"x" * 100] * 50)

    with pytest.raises(AnswerTooLarge):
        _ = await list_page(httpx2.Response(200, stream=stream), max_bytes=250)

    assert stream.sent == 3


async def test_a_page_of_one_byte_pieces_is_read() -> None:
    for encoding in ENCODINGS:
        stream = Chunks(*[bytes([b]) for b in packed(encoding, body(DOCUMENT))], b"")
        response = httpx2.Response(200, headers={"Content-Encoding": encoding}, stream=stream)

        page, _ = await list_page(response)

        assert [e.id for e in page.entries] == [3301]


@pytest.mark.parametrize("more", range(1, 10))
async def test_what_is_still_to_come_out_when_all_has_gone_in_is_read(more: int) -> None:
    """A raw stream has no checksum after it, so its last bytes can wait inside zlib."""
    whole = body(DOCUMENT)
    stream = Chunks(packed("Deflate", whole.ljust(PIECE + more)))
    response = httpx2.Response(200, headers={"Content-Encoding": "deflate"}, stream=stream)

    page, _ = await list_page(response, max_bytes=2 * PIECE)

    assert [e.id for e in page.entries] == [3301]


@pytest.mark.parametrize("encoding", ["gzip", "deflate", "Deflate"])
@pytest.mark.parametrize("apart", [True, False])
async def test_data_after_the_end_of_the_stream_is_refused_at_once(
    encoding: str,
    apart: bool,  # noqa: FBT001 -- a parametrised flag, not a switch
) -> None:
    whole = packed(encoding, body(DOCUMENT))
    start = [whole, b"x"] if apart else [whole + b"x"]
    stream = Chunks(*start, *[b"x" * 1000] * 50)
    response = httpx2.Response(200, headers={"Content-Encoding": encoding}, stream=stream)

    with pytest.raises(UnexpectedAnswer):
        _ = await list_page(response)

    assert stream.sent == len(start)


@pytest.mark.parametrize("step", [1, 2, 10**9])
async def test_a_page_of_several_gzip_members_is_read_whole(step: int) -> None:
    """A gzip body may hold several members, one after the other: all of them are the page."""
    whole = body(DOCUMENT, VERSION)
    data = gzip.compress(whole[:9]) + gzip.compress(b"") + gzip.compress(whole[9:])
    stream = Chunks(*[data[at : at + step] for at in range(0, len(data), step)])
    response = httpx2.Response(200, headers={"Content-Encoding": "gzip"}, stream=stream)

    page, _ = await list_page(response)

    assert [e.id for e in page.entries] == [3301, 3305]


@pytest.mark.parametrize(
    "after",
    [b"\0" * 10, b"\x1f", b"\x1f\x8b", b"\x1fx", b"\x1f\x8bno member"],
    ids=["padding", "a first byte", "a start", "junk", "a broken member"],
)
async def test_what_follows_a_member_and_is_no_whole_member_is_refused(after: bytes) -> None:
    whole = gzip.compress(body(DOCUMENT))
    stream = Chunks(whole, after)
    response = httpx2.Response(200, headers={"Content-Encoding": "gzip"}, stream=stream)

    with pytest.raises(UnexpectedAnswer):
        _ = await list_page(response)


async def test_compressed_data_that_unpacks_to_nothing_counts_too() -> None:
    packer = zlib.compressobj(wbits=31)
    start = packer.compress(b"") + packer.flush(zlib.Z_SYNC_FLUSH)
    stream = Chunks(start, *[b"\0\0\0\xff\xff" * 1000] * 100)  # empty blocks
    response = httpx2.Response(200, headers={"Content-Encoding": "gzip"}, stream=stream)

    with pytest.raises(AnswerTooLarge):
        _ = await list_page(response, max_bytes=20_000)

    assert stream.sent == 5


@pytest.mark.parametrize("body_", ["junk", "cut off", "fine", "endless"])
async def test_the_body_of_an_error_is_read_within_bounds(body_: str) -> None:
    detail = gzip.compress(b'{"detail": "Invalid page."}')
    streams = {
        "junk": Chunks(b"no gzip", *[b"x" * 1000] * 500),
        "cut off": Chunks(detail[:-9]),
        "fine": Chunks(detail),
        "endless": Chunks(detail, *[b"x" * 1000] * 500),
    }
    stream = streams[body_]
    headers = {"Content-Encoding": "gzip"}

    with pytest.raises(NotFound, match="Page 1 of the trash"):
        _ = await list_page(httpx2.Response(404, headers=headers, stream=stream))

    assert stream.sent <= 67  # 64 KiB of it


@pytest.mark.parametrize("encoding", ["", "gzip", "deflate", "zstd"])
@pytest.mark.parametrize("large", [False, True])
async def test_the_words_of_an_error_are_read_whatever_packs_them_and_cut_not_emptied(
    encoding: str,
    large: bool,  # noqa: FBT001 -- a parametrised flag, not a switch
) -> None:
    text = AI_DISABLED_BODY.encode() + b" " * 200_000 if large else b'{"document_id": ["wrong"]}'
    data = zstd.compress(text) if encoding == "zstd" else packed(encoding or "identity", text)
    headers = {"Content-Encoding": encoding} if encoding else {}

    def answer(_: httpx2.Request) -> httpx2.Response:
        return httpx2.Response(400, headers=headers, stream=Chunks(data))

    client, _ = streaming(answer)
    reader = PaperlessTrashReader(client)
    seen: list[PaperlessMcpError] = []
    for call in (
        reader.read_trash(entries=5, max_bytes=100),
        reader.list_trash(page=1, page_size=5, max_bytes=100),
    ):
        with pytest.raises(PaperlessMcpError) as raised:
            _ = await call
        seen.append(raised.value)

    known = error_for_status(httpx2.Response(400, content=text))
    assert [(type(error), error.message) for error in seen] == [(type(known), known.message)] * 2
    assert "wrong" in known.message or isinstance(known, FeatureUnavailable)


async def test_a_stream_whose_end_is_missing_is_refused_although_its_text_is_whole() -> None:
    whole = gzip.compress(body(DOCUMENT))[:-8]
    response = httpx2.Response(200, headers={"Content-Encoding": "gzip"}, stream=Chunks(whole))

    with pytest.raises(UnexpectedAnswer):
        _ = await list_page(response)


async def test_a_raw_stream_that_starts_like_a_zlib_one_is_read() -> None:
    """The first byte of both can be 0x08; only the second tells them apart."""
    whole = body(DOCUMENT)
    size = len(whole).to_bytes(2, "little")
    stored = b"\x08" + size + bytes(255 - b for b in size) + whole + b"\x01\0\0\xff\xff"
    assert int.from_bytes(stored[:2]) % 31
    response = httpx2.Response(200, headers={"Content-Encoding": "deflate"}, stream=Chunks(stored))

    page, _ = await list_page(response)

    assert [e.id for e in page.entries] == [3301]


MEMORY = """
import asyncio, gzip, resource, sys, zlib, httpx2
from mcp_server_paperless.domain.errors import PaperlessMcpError
from mcp_server_paperless.paperless.auth import StaticTokenProvider
from mcp_server_paperless.paperless.client import PaperlessClient, RetryPolicy
from mcp_server_paperless.paperless.trash import PaperlessTrashReader

EMPTY = b'{"count":0,"next":null,"previous":null,"results":[]}'
packer = zlib.compressobj(wbits=31)
start = packer.compress(b"") + packer.flush(zlib.Z_SYNC_FLUSH)
pieces, encoding, status = {
    "trail": ([gzip.compress(EMPTY)] + [b"x" * 65536] * 1024, "gzip", 200),
    "deflate trail": ([zlib.compress(EMPTY)] + [b"x" * 65536] * 1024, "deflate", 200),
    "empty": ([start] + [bytes([0, 0, 0, 255, 255]) * 13000] * 1024, "gzip", 200),
    "bomb": ([gzip.compress(b" " * 300_000_000)], "gzip", 200),
    "error": ([gzip.compress(EMPTY)] + [b"x" * 65536] * 1024, "gzip", 500),
}[sys.argv[1]]


class Body(httpx2.AsyncByteStream):
    async def __aiter__(self):
        for piece in pieces:
            yield piece


async def main():
    answer = httpx2.Response(status, headers={"Content-Encoding": encoding}, stream=Body())
    async with httpx2.AsyncClient(
        base_url="http://x", transport=httpx2.MockTransport(lambda _: answer)
    ) as http:
        client = PaperlessClient(
            http, StaticTokenProvider("t"), retry=RetryPolicy(), upload_timeout=5
        )
        await PaperlessTrashReader(client).list_trash(page=1, page_size=1, max_bytes=1_000_000)


before = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
try:
    asyncio.run(main())
except PaperlessMcpError:
    print(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss - before)
"""


@pytest.mark.parametrize("how", ["trail", "deflate trail", "empty", "bomb", "error"])
def test_a_hostile_compressed_answer_takes_little_memory_of_the_process(how: str) -> None:
    done = subprocess.run(  # noqa: S603 -- this interpreter and a script of this file
        [sys.executable, "-c", MEMORY, how], capture_output=True, text=True, check=True, timeout=60
    )

    unit = 1 if sys.platform == "darwin" else 1024
    assert int(done.stdout) * unit < 40_000_000


@pytest.mark.parametrize("encoding", ["br", "zstd", "x-unknown", "gzip, gzip"])
async def test_a_page_compressed_in_another_way_is_refused_unread(encoding: str) -> None:
    stream = Chunks(b"anything")
    response = httpx2.Response(200, headers={"Content-Encoding": encoding}, stream=stream)

    with pytest.raises(AnswerCompressed) as raised:
        _ = await list_page(response)

    assert "proxy between this server and Paperless" in (raised.value.hint or "")
    assert stream.sent == 0


@pytest.mark.parametrize("encoding", ["gzip", "deflate"])
@pytest.mark.parametrize("broken", ["no such thing", "cut off"])
async def test_a_compressed_page_that_is_broken_is_an_unexpected_answer(
    encoding: str, broken: str
) -> None:
    whole = packed(encoding, body(DOCUMENT))
    stream = Chunks(whole[: len(whole) // 2] if broken == "cut off" else b"no such thing")
    response = httpx2.Response(200, headers={"Content-Encoding": encoding}, stream=stream)

    with pytest.raises(UnexpectedAnswer, match="unexpected response for GET /api/trash/"):
        _ = await list_page(response)


@pytest.mark.parametrize("encoding", ["gzip", "deflate"])
async def test_ids_are_found_behind_a_proxy_that_compresses_every_answer(encoding: str) -> None:
    asked: list[str] = []

    def answer(request: httpx2.Request) -> httpx2.Response:
        asked.append(request.url.params["page_size"])
        stream = Chunks(packed(encoding, body(DOCUMENT, VERSION)))
        return httpx2.Response(200, headers={"Content-Encoding": encoding}, stream=stream)

    client, _ = streaming(answer)
    documents = FakePaperless(seeded(), user="admin")
    taxonomy = TaxonomyResolver(documents, StaticTokenProvider("t"), ttl=1.0)
    scan = TrashScan(PaperlessTrashReader(client), documents, taxonomy)

    entries, small = await scan.require([3301])

    assert [e.id for e in entries] == [3301]
    assert small
    assert asked == ["1000", "100"]
