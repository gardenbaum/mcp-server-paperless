"""Notes and deletion of PaperlessDocumentWriter on the Paperless 3.6.1 wire format.

3.6.1 answers a note POST with the notes as they were before it (decision-116): the new note is
read from a GET of the notes afterwards, as the one that was not there before.
"""

import json
from datetime import UTC, datetime
from typing import TYPE_CHECKING

import httpx2
import pytest

from adapter.conftest import streaming
from mcp_server_paperless.domain.errors import (
    NotFound,
    PaperlessMcpError,
    PermissionDenied,
    UpstreamUnavailable,
    Validation,
)
from mcp_server_paperless.paperless.documents import PaperlessDocumentWriter

if TYPE_CHECKING:
    from adapter.conftest import ClientFactory

pytestmark = pytest.mark.anyio

type Json = dict[str, object]

ADMIN: Json = {"id": 2, "username": "admin", "first_name": "", "last_name": ""}
FIRST: Json = {
    "id": 2,
    "note": "first note",
    "format": "plain",
    "created": "2026-11-12T22:13:06.976346Z",
    "user": ADMIN,
}
SECOND: Json = {
    "id": 3,
    "note": "second note",
    "format": "plain",
    "created": "2026-11-12T22:13:07.094018Z",
    "user": ADMIN,
}


class Recorded:
    """Answers every request with one body and records method, path, query and JSON body."""

    def __init__(self, body: object, status: int = 200) -> None:
        self.body: object = body
        self.status: int = status
        self.sent: list[tuple[str, str, dict[str, str], object]] = []

    def __call__(self, request: httpx2.Request) -> httpx2.Response:
        payload: object = json.loads(request.content) if request.content else None
        self.sent.append((request.method, request.url.path, dict(request.url.params), payload))
        if self.body is None:
            return httpx2.Response(self.status)
        return httpx2.Response(self.status, json=self.body)


class Notes:
    """Paperless 3.6.1: a POST answers the notes before it, a GET the notes after it."""

    def __init__(self, before: list[Json], after: list[Json]) -> None:
        self.before: list[Json] = before
        self.after: list[Json] = after
        self.sent: list[tuple[str, str, object]] = []

    def __call__(self, request: httpx2.Request) -> httpx2.Response:
        payload: object = json.loads(request.content) if request.content else None
        self.sent.append((request.method, request.url.path, payload))
        return httpx2.Response(200, json=self.before if request.method == "POST" else self.after)


async def test_a_note_is_posted_as_text_and_the_new_one_is_read_again(
    make_client: ClientFactory,
) -> None:
    server = Notes([FIRST], [FIRST, SECOND])

    note = await PaperlessDocumentWriter(make_client(server)).add_note(1, "second note")

    assert server.sent == [
        ("POST", "/api/documents/1/notes/", {"note": "second note", "format": "plain"}),
        ("GET", "/api/documents/1/notes/", None),
    ]
    assert (note.id, note.note, note.user) == (3, "second note", "admin")
    assert note.created == datetime(2026, 11, 12, 22, 13, 7, 94018, tzinfo=UTC)


async def test_a_note_of_the_same_text_that_was_there_before_is_never_the_new_one() -> None:
    twin: Json = {**SECOND, "id": 5}
    client, _ = streaming(Notes([SECOND], [SECOND, twin]))

    note = await PaperlessDocumentWriter(client).add_note(1, "second note")

    assert note.id == 5


async def test_a_note_already_in_the_answer_is_not_the_new_one() -> None:
    # 3.5.1 answered with the new note in the list; 3.6.1 never does, so no note there is new.
    client, _ = streaming(Notes([FIRST, SECOND], [FIRST, SECOND]))

    with pytest.raises(PaperlessMcpError, match="unexpected response") as raised:
        _ = await PaperlessDocumentWriter(client).add_note(1, "second note")

    assert "may have been applied" in (raised.value.hint or "")


async def test_the_new_note_is_the_highest_id_whatever_the_order() -> None:
    client, _ = streaming(Notes([], [SECOND, FIRST]))

    note = await PaperlessDocumentWriter(client).add_note(1, "second note")

    assert note.id == 3


async def test_a_save_error_in_the_answer_is_a_validation_error() -> None:
    # Paperless answers 200 with an error object, not a list, when it cannot save the note.
    saved_nothing = {"error": "Error saving note, check logs for more detail."}
    client, _ = streaming(lambda _: httpx2.Response(200, json=saved_nothing))

    with pytest.raises(Validation) as raised:
        _ = await PaperlessDocumentWriter(client).add_note(1, "x")

    assert raised.value.message == "Paperless could not save the note."
    assert raised.value.hint == "Check the Paperless log for the reason."


async def test_notes_without_a_new_one_are_unexpected() -> None:
    client, _ = streaming(Notes([], []))

    with pytest.raises(PaperlessMcpError, match="unexpected response") as raised:
        _ = await PaperlessDocumentWriter(client).add_note(1, "x")

    assert "may have been applied" in (raised.value.hint or "")


async def test_notes_that_cannot_be_read_again_may_hold_the_new_one() -> None:
    def handler(request: httpx2.Request) -> httpx2.Response:
        return httpx2.Response(200, json=[]) if request.method == "POST" else httpx2.Response(503)

    client, _ = streaming(handler)

    with pytest.raises(PaperlessMcpError, match="could not be read again") as raised:
        _ = await PaperlessDocumentWriter(client).add_note(1, "x")

    assert type(raised.value) is PaperlessMcpError
    assert "may have been applied" in (raised.value.hint or "")


async def test_a_document_gone_before_the_notes_are_read_again_is_not_found() -> None:
    def handler(request: httpx2.Request) -> httpx2.Response:
        if request.method == "POST":
            return httpx2.Response(200, json=[])
        return httpx2.Response(404, json={"detail": "Not found."})

    client, _ = streaming(handler)

    with pytest.raises(NotFound, match="No document 1"):
        _ = await PaperlessDocumentWriter(client).add_note(1, "x")


@pytest.mark.parametrize(
    ("status", "error"),
    [(404, NotFound), (403, PermissionDenied), (400, Validation)],
)
async def test_a_refused_note_is_a_domain_error(
    make_client: ClientFactory, status: int, error: type[Exception]
) -> None:
    server = Recorded({"detail": "Not found."}, status)

    with pytest.raises(error):
        _ = await PaperlessDocumentWriter(make_client(server)).add_note(9, "x")


async def test_a_missing_document_for_a_note_names_the_search_tool(
    make_client: ClientFactory,
) -> None:
    server = Recorded({"detail": "Not found."}, 404)

    with pytest.raises(NotFound, match="No document 9") as raised:
        _ = await PaperlessDocumentWriter(make_client(server)).add_note(9, "x")

    assert raised.value.hint
    assert "search_documents" in raised.value.hint


async def test_a_note_is_deleted_by_id_in_the_query(make_client: ClientFactory) -> None:
    server = Recorded([SECOND])

    await PaperlessDocumentWriter(make_client(server)).delete_note(1, 2)

    assert server.sent == [("DELETE", "/api/documents/1/notes/", {"id": "2"}, None)]


async def test_a_note_that_is_not_there_is_not_found_with_a_hint(
    make_client: ClientFactory,
) -> None:
    server = Recorded({"detail": "No Note matches the given query."}, 404)

    with pytest.raises(NotFound) as raised:
        await PaperlessDocumentWriter(make_client(server)).delete_note(1, 7)

    assert raised.value.message == "No note 7 exists on document 1 that this user may see."
    assert raised.value.hint == "List the notes with get_document and include notes."


async def test_a_note_the_user_may_not_delete_is_permission_denied(
    make_client: ClientFactory,
) -> None:
    server = Recorded({"detail": "You do not have permission to perform this action."}, 403)

    with pytest.raises(PermissionDenied):
        await PaperlessDocumentWriter(make_client(server)).delete_note(1, 2)


async def test_a_document_is_deleted_with_a_bare_delete(make_client: ClientFactory) -> None:
    server = Recorded(None, 204)

    await PaperlessDocumentWriter(make_client(server)).delete_document(1)

    assert server.sent == [("DELETE", "/api/documents/1/", {}, None)]


@pytest.mark.parametrize(
    ("status", "error"),
    [(404, NotFound), (403, PermissionDenied)],
)
async def test_a_document_that_cannot_be_deleted_is_a_domain_error(
    make_client: ClientFactory, status: int, error: type[Exception]
) -> None:
    server = Recorded({"detail": "No Document matches the given query."}, status)

    with pytest.raises(error):
        await PaperlessDocumentWriter(make_client(server)).delete_document(9)


async def test_a_missing_document_is_not_found_with_a_hint(make_client: ClientFactory) -> None:
    server = Recorded({"detail": "No Document matches the given query."}, 404)

    with pytest.raises(NotFound, match="No document 9") as raised:
        await PaperlessDocumentWriter(make_client(server)).delete_document(9)

    assert raised.value.hint
    assert "search_documents" in raised.value.hint


class Failing:
    """Answers every request with 503 and counts them."""

    def __init__(self) -> None:
        self.calls: list[str] = []

    def __call__(self, request: httpx2.Request) -> httpx2.Response:
        self.calls.append(request.url.path)
        return httpx2.Response(503)


async def test_a_failed_note_deletion_is_never_retried() -> None:
    # A repeated DELETE would answer 404 after the first one succeeded: report the failure once.
    server = Failing()
    client, sleep = streaming(server)

    with pytest.raises(UpstreamUnavailable):
        await PaperlessDocumentWriter(client).delete_note(1, 2)

    assert len(server.calls) == 1
    assert sleep.delays == []


async def test_a_failed_document_deletion_is_never_retried() -> None:
    server = Failing()
    client, sleep = streaming(server)

    with pytest.raises(UpstreamUnavailable):
        await PaperlessDocumentWriter(client).delete_document(1)

    assert len(server.calls) == 1
    assert sleep.delays == []


async def test_a_failed_note_post_is_not_retried_either() -> None:
    calls: list[str] = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        calls.append(request.url.path)
        return httpx2.Response(503)

    client, _ = streaming(handler)

    with pytest.raises(UpstreamUnavailable):
        _ = await PaperlessDocumentWriter(client).add_note(1, "x")

    assert len(calls) == 1


async def test_the_new_note_is_the_newest_one_with_the_text_that_was_sent() -> None:
    # Another user's note can land between the POST and the read: pick by text, then by id.
    rival: Json = {**SECOND, "id": 4, "note": "written by somebody else", "user": ADMIN}
    twin: Json = {**SECOND, "id": 1}
    client, _ = streaming(Notes([], [twin, SECOND, rival]))

    note = await PaperlessDocumentWriter(client).add_note(1, "second note")

    assert note.id == 3


async def test_notes_without_a_new_one_of_that_text_are_unexpected() -> None:
    # Never another note: Paperless stores the text as it is, without the whitespace around it.
    client, _ = streaming(Notes([FIRST], [FIRST, SECOND]))

    with pytest.raises(PaperlessMcpError, match="unexpected response") as raised:
        _ = await PaperlessDocumentWriter(client).add_note(1, "a third note")

    assert "may have been applied" in (raised.value.hint or "")


async def test_the_whitespace_paperless_drops_around_a_note_is_no_other_text() -> None:
    client, _ = streaming(Notes([FIRST], [FIRST, SECOND]))

    note = await PaperlessDocumentWriter(client).add_note(1, "\n  second note\u00a0\t")

    assert note.id == 3


async def test_a_markdown_note_is_told_apart_from_a_plain_one_of_the_same_text(
    make_client: ClientFactory,
) -> None:
    newer = {**SECOND, "id": 9, "format": "plain"}
    server = Notes([FIRST], [FIRST, {**SECOND, "format": "markdown"}, newer])

    note = await PaperlessDocumentWriter(make_client(server)).add_note(1, "second note", "markdown")

    assert server.sent[0] == (
        "POST",
        "/api/documents/1/notes/",
        {"note": "second note", "format": "markdown"},
    )
    assert (note.id, note.format) == (3, "markdown")


async def test_notes_without_a_new_one_of_that_format_are_unexpected(
    make_client: ClientFactory,
) -> None:
    writer = PaperlessDocumentWriter(make_client(Notes([FIRST], [FIRST, SECOND])))

    with pytest.raises(PaperlessMcpError, match="unexpected response"):
        _ = await writer.add_note(1, "second note", "markdown")
