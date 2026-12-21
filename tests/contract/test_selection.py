"""Contract of selections: of documents (decision-69) and of toolsets (decision-97).

Documents: a whole selection in one request, and rows with chosen fields.

Toolsets: what a toolset selected read-only (`name:read`, PLMCP-90.1) leaves of downloads and
prompts is decided at the start; these tests run the assembled server on the ports of a contract
backend, so that what is left still works there. A wrong selection stops the server before it
builds a port, and the selection its message names starts one.
"""

import base64
import io
import json
import uuid
import zipfile
from dataclasses import fields
from datetime import date, timedelta
from typing import TYPE_CHECKING, cast

import pytest
from fakes.accounts import PUBLIC_ASN, PUBLIC_NOTE
from fastmcp import Client
from harness import paperless_settings, server_settings
from mcp.shared.exceptions import MCPError
from mcp.types import BlobResourceContents, EmbeddedResource, TextContent
from pydantic import ValidationError

from contract.serving import assemble
from mcp_server_paperless.domain.documents import DocumentQuery
from mcp_server_paperless.domain.errors import (
    AnswerTooLarge,
    InvalidConfiguration,
    NotFound,
    PermissionDenied,
    Validation,
)
from mcp_server_paperless.domain.selection import DocumentRow, SelectionFilters
from mcp_server_paperless.paperless.auth import StaticTokenProvider
from mcp_server_paperless.server import NO_TOOLS, create_server
from mcp_server_paperless.server import Ports as ServerPorts
from mcp_server_paperless.services.documents import DocumentService
from mcp_server_paperless.services.taxonomy import TaxonomyResolver
from mcp_server_paperless.tools._shared import TOOL_TOOLSETS

if TYPE_CHECKING:
    from collections.abc import Callable, Sequence
    from pathlib import Path

    from fastmcp import FastMCP
    from fastmcp.client.client import CallToolResult
    from pydantic import JsonValue

    from contract.conftest import Backend, Ports
    from mcp_server_paperless.domain.documents import DocumentPage
    from mcp_server_paperless.domain.selection import ReadField
    from mcp_server_paperless.paperless.client import PaperlessClient

pytestmark = [pytest.mark.anyio, pytest.mark.decision("decision-69")]

SELECT, ROWS = "DocumentReader.select_documents", "DocumentReader.read_rows"
PUBLIC, PRIVATE = "e2e-public-invoice", "e2e-private-note"
MISSING = 999_999_999
LIMIT = 1001
BYTES = 64 * 1024 * 1024
FIELDS = cast("tuple[ReadField, ...]", tuple(n for n in DocumentRow.model_fields if n != "id"))


async def select(ports: Ports, query: DocumentQuery, limit: int = LIMIT) -> DocumentPage:
    return await ports.documents.select_documents(query, limit=limit, max_bytes=BYTES)


async def seeded(ports: Ports, title: str) -> int:
    query = DocumentQuery(title_contains=title)
    [hit] = (await ports.documents.search_documents(query, page=1, page_size=2)).hits
    return hit.id


async def row(ports: Ports, document: int, *fields: ReadField) -> DocumentRow:
    [found] = await ports.documents.read_rows([document], fields, max_bytes=BYTES)
    return found


async def tag(ports: Ports, name: str) -> int:
    tags = await ports.taxonomy.list_taxonomy("tag")
    return next(item.id for item in tags if item.name == name)


@pytest.mark.contract(SELECT)
async def test_every_filter_selects_what_it_searches_and_leaves_something_out(
    backend: Backend,
) -> None:
    ports = backend.admin
    taxonomy = TaxonomyResolver(ports.taxonomy, StaticTokenProvider("t"), ttl=60.0)
    service = DocumentService(ports.documents, ports.trash, taxonomy, web_url="https://p.example")
    both = DocumentQuery(title_contains="e2e-p")
    found = (await ports.documents.search_documents(both, page=1, page_size=3)).hits
    private = next(hit.id for hit in found if hit.title == PRIVATE)
    first, last = min(hit.created for hit in found), max(hit.created for hit in found)
    added = [hit.added.date() for hit in found]
    day = timedelta(days=1)
    # Later tests may change a seeded document on the live stack; nothing is changed tomorrow.
    today = max(date.today(), *added)  # noqa: DTZ011 -- two days are far enough apart
    cases: dict[str, tuple[object, set[str]]] = {
        "query": ("acme", {PUBLIC}),
        "more_like_id": (private, {PUBLIC}),
        "title_contains": ("e2e-public", {PUBLIC}),
        "correspondent": ("e2e-acme", {PUBLIC}),
        "document_type": ("e2e-invoice", {PUBLIC}),
        "storage_path": ("e2e-archive", {PUBLIC}),
        "has_correspondent": (True, {PUBLIC}),
        "has_document_type": (False, {PRIVATE}),
        "has_storage_path": (True, {PUBLIC}),
        "has_tags": (False, set()),
        "tags_all": (["e2e-finance", "e2e-invoices"], {PUBLIC}),
        "tags_any": (["e2e-private"], {PRIVATE}),
        "tags_none": (["e2e-private"], {PUBLIC}),
        "created_from": (last + day, set()),
        "created_to": (first - day, set()),
        "modified_from": (today + day, set()),
        "modified_to": (min(added) - day, set()),
        "asn_from": (PUBLIC_ASN + 1, {PRIVATE}),
        "asn_to": (PUBLIC_ASN, {PUBLIC}),
        "file_name_contains": ("PUBLIC-inv", {PUBLIC}),
        "added_from": (max(added) + day, set()),
        "added_to": (min(added) - day, set()),
        "owner": ("admin", {PRIVATE}),
        "inbox": (True, {PUBLIC}),
        "custom_field_query": (["e2e-string", "exact", "hello"], {PUBLIC}),
        "has_duplicates": (True, set()),
    }
    assert set(cases) == set(SelectionFilters.model_fields)
    backend.rebuild_search_index()

    for name, (value, expected) in cases.items():
        filters = SelectionFilters.model_validate({"title_contains": "e2e-p", name: value})
        query = await service.resolved(*filters.parts())
        searched = await ports.documents.search_documents(query, page=1, page_size=100)
        selected = await select(ports, query)
        assert {hit.title for hit in selected.hits} == expected, name
        assert {hit.id for hit in searched.hits} == {hit.id for hit in selected.hits}, name


@pytest.mark.parametrize("expression", [["AND", []], ["OR", []]])
@pytest.mark.contract(SELECT)
async def test_a_custom_field_query_without_a_condition_is_rejected(
    backend: Backend, expression: list[JsonValue]
) -> None:
    with pytest.raises(Validation, match="nonempty"):
        _ = await select(backend.admin, DocumentQuery(custom_field_query=expression))


@pytest.mark.contract(SELECT)
async def test_a_selection_tells_the_count_beyond_its_limit(backend: Backend) -> None:
    query = DocumentQuery(title_contains="e2e-p", ordering="title")

    cut, whole = await select(backend.admin, query, 1), await select(backend.admin, query)

    assert [hit.title for hit in cut.hits] == [PRIVATE]
    assert (cut.count, cut.next_page) == (2, 2)
    assert [hit.title for hit in whole.hits] == [PRIVATE, PUBLIC]
    assert (whole.count, whole.next_page) == (2, None)


@pytest.mark.contract(SELECT)
async def test_ids_combine_with_other_filters(backend: Backend) -> None:
    public, private = await seeded(backend.admin, PUBLIC), await seeded(backend.admin, PRIVATE)
    finance = await tag(backend.admin, "e2e-finance")
    query = DocumentQuery(ids=(public, private, MISSING), tags_all=(finance,))

    assert [hit.id for hit in (await select(backend.admin, query)).hits] == [public]


@pytest.mark.contract(SELECT)
async def test_a_tag_that_is_gone_matches_nothing_and_excludes_nothing(backend: Backend) -> None:
    # What a saved view with a deleted tag in a rule becomes.
    mine = DocumentQuery(title_contains="e2e-p")

    async def count(**filters: object) -> int:
        return (await select(backend.admin, mine.model_copy(update=filters))).count

    assert await count(tags_all=(MISSING,)) == 0
    assert await count(tags_any=(MISSING,)) == 0
    assert await count(tags_none=(MISSING,)) == 2


@pytest.mark.contract(SELECT)
async def test_a_restricted_user_selects_only_documents_it_may_see(backend: Backend) -> None:
    mine = DocumentQuery(title_contains="e2e-p")

    assert [hit.title for hit in (await select(backend.reader, mine)).hits] == [PUBLIC]
    with pytest.raises(PermissionDenied):
        _ = await select(backend.blind, mine)
    private = await seeded(backend.admin, PRIVATE)
    with pytest.raises(NotFound, match=f"document {private}"):
        _ = await select(backend.reader, DocumentQuery(more_like=private))


@pytest.mark.contract(SELECT)
async def test_a_selection_paperless_rejects_or_that_is_too_large(backend: Backend) -> None:
    with pytest.raises(Validation, match="e2e-nope"):
        _ = await select(
            backend.admin, DocumentQuery(custom_field_query=["e2e-nope", "exact", "x"])
        )
    with pytest.raises(AnswerTooLarge):
        _ = await backend.admin.documents.select_documents(
            DocumentQuery(title_contains="e2e-p"), limit=LIMIT, max_bytes=50
        )


@pytest.mark.parametrize("name", FIELDS)
@pytest.mark.contract(ROWS)
async def test_a_row_has_the_field_asked_for_and_no_other(
    backend: Backend, name: ReadField
) -> None:
    public = await seeded(backend.admin, PUBLIC)

    found = await row(backend.admin, public, name)

    given = found.model_dump(exclude_none=True)
    # Nothing of the seed sets an owner on the public document.
    assert set(given) == ({"id"} if name == "owner" else {"id", name})
    assert found.id == public


@pytest.mark.contract(ROWS)
async def test_rows_tell_what_a_single_read_tells(backend: Backend) -> None:
    ports = backend.admin
    for title in (PUBLIC, PRIVATE):
        one = await ports.documents.get_document(await seeded(ports, title))

        found = await row(ports, one.id, *FIELDS)

        told, both = found.model_dump(), one.model_dump()
        same = set(FIELDS) - {"notes", "version_count"}
        assert {name: told[name] for name in same} == {name: both[name] for name in same}
        assert found.version_count == len(one.versions)
        assert found.notes == await ports.documents.list_document_notes(one.id)
    public = await row(ports, await seeded(ports, PUBLIC), *FIELDS)
    assert public.archive_serial_number == PUBLIC_ASN
    assert [(note.note, note.user) for note in public.notes or ()] == [(PUBLIC_NOTE, "admin")]
    private = await row(ports, await seeded(ports, PRIVATE), "owner")
    assert private.owner is not None


@pytest.mark.contract(ROWS)
async def test_rows_leave_out_what_the_user_may_not_see(backend: Backend) -> None:
    public, private = await seeded(backend.admin, PUBLIC), await seeded(backend.admin, PRIVATE)
    wanted = [private, public, MISSING]

    rows = await backend.reader.documents.read_rows(wanted, ("title",), max_bytes=BYTES)

    assert [(found.id, found.title) for found in rows] == [(public, PUBLIC)]
    assert await backend.reader.documents.read_rows([], ("title",), max_bytes=BYTES) == ()
    with pytest.raises(PermissionDenied):
        _ = await backend.blind.documents.read_rows([public], ("title",), max_bytes=BYTES)
    with pytest.raises(AnswerTooLarge):
        _ = await backend.admin.documents.read_rows([public], ("title",), max_bytes=10)


@pytest.mark.contract(ROWS)
@pytest.mark.decision("decision-126")
async def test_rows_and_records_hold_no_notes_for_a_user_who_may_not_view_notes(
    backend: Backend,
) -> None:
    # 3.6.2 empties the notes of a document for a user without `view_note` (#15077).
    public = await seeded(backend.admin, PUBLIC)

    found = await row(backend.reader, public, "notes")
    record = await backend.reader.documents.get_document(public)

    with pytest.raises(PermissionDenied):
        _ = await backend.reader.documents.list_document_notes(public)
    assert found.notes == ()
    assert record.notes_count == 0
    assert (await backend.admin.documents.get_document(public)).notes_count == 1


@pytest.mark.contract(ROWS)
async def test_a_row_says_whether_the_user_may_change_it(backend: Backend) -> None:
    [viewed, changed] = backend.new_documents(2)
    grantee = backend.restricted(frozenset({"view_document"}), view=[viewed], change=[changed])

    rows = await grantee.documents.read_rows(
        [viewed, changed], ("user_can_change",), max_bytes=BYTES
    )

    assert {found.id: found.user_can_change for found in rows} == {viewed: False, changed: True}


# --- toolsets selected read-only (PLMCP-90.1, decision-97)

FILE, ARCHIVE = "DocumentReader.get_document_file", "AdminReader.download_documents"
OPEN_FILE, OPEN_ARCHIVE = "DocumentReader.open_document_file", "AdminReader.open_archive"
SEARCH = "DocumentReader.search_documents"
PROMPTS = {"triage_inbox", "find_document", "annual_review", "cleanup_taxonomy"}

type Json = dict[str, object]


def text_document(backend: Backend) -> tuple[int, bytes]:
    """A new plain text document of the admin (no OCR on the live stack) and its file."""
    title = f"contract-download-{uuid.uuid4().hex}"
    content = f"{title} words to download".encode()
    return backend.upload(title, f"{title}.txt", content, "text/plain"), content


def serving(ports: Ports, root: Path, *toolsets: str) -> FastMCP:
    """The server over stdio with `root` for downloads: the only way saving is offered."""
    settings = server_settings(10.0, toolsets=toolsets, download_dirs=[str(root)])
    return assemble(ports, settings, stdio=True)


def report(result: CallToolResult) -> tuple[Json, bytes | None]:
    """What a download tool answers, and the bytes it attaches (None when nothing is)."""
    assert not result.is_error, result.content
    first, *rest = result.content
    assert isinstance(first, TextContent)
    if not rest:
        return cast("Json", json.loads(first.text)), None
    [embedded] = rest
    assert isinstance(embedded, EmbeddedResource)
    assert isinstance(embedded.resource, BlobResourceContents)
    return cast("Json", json.loads(first.text)), base64.b64decode(embedded.resource.blob)


def members(archive: bytes) -> list[bytes]:
    with zipfile.ZipFile(io.BytesIO(archive)) as opened:
        return [opened.read(name) for name in opened.namelist()]


# --- downloads


@pytest.mark.decision("decision-97")
@pytest.mark.contract(FILE)
@pytest.mark.contract(ARCHIVE)
async def test_a_read_only_toolset_attaches_the_file_from_paperless_and_saves_nothing(
    backend: Backend, tmp_path: Path
) -> None:
    document, content = text_document(backend)
    server = serving(backend.admin, tmp_path, "core:read", "admin:read")
    saving = {"save_dir": str(tmp_path), "confirm": True}
    archive = {"document_ids": [document], "content": "originals"}

    async with Client(server) as client:
        tools = {tool.name: tool for tool in await client.list_tools()}
        one = await client.call_tool("download_document", {"document_id": document})
        both = await client.call_tool("bulk_download", archive)
        refused = [
            await client.call_tool(name, {**arguments, **saving}, raise_on_error=False)
            for name, arguments in (
                ("download_document", {"document_id": document}),
                ("bulk_download", archive),
            )
        ]

    for name in ("download_document", "bulk_download"):
        assert "save_dir" not in cast("Json", tools[name].input_schema["properties"]), name
    found, attached = report(one)
    assert attached == content
    assert (found["document_id"], found["delivered"]) == (document, True)
    assert "save_dir" not in str(found["note"])  # no hint to what is not there
    zipped, archived = report(both)
    assert archived is not None
    assert members(archived) == [content]
    assert zipped["delivered"] is True
    for result in refused:
        assert result.is_error
        assert "save_dir" in str(result.content)
    assert list(tmp_path.iterdir()) == []  # noqa: ASYNC240 -- a test looking at its directory


@pytest.mark.decision("decision-97")
@pytest.mark.contract(OPEN_FILE)
@pytest.mark.contract(OPEN_ARCHIVE)
async def test_beside_a_read_only_toolset_the_writable_one_still_saves_from_paperless(
    backend: Backend, tmp_path: Path
) -> None:
    document, content = text_document(backend)
    archive = {"document_ids": [document], "content": "originals", "save_dir": str(tmp_path)}

    async with Client(serving(backend.admin, tmp_path, "core:read", "admin")) as client:
        attached = await client.call_tool("download_document", {"document_id": document})
        saved = await client.call_tool("bulk_download", {**archive, "save_as": "both.zip"})
    async with Client(serving(backend.admin, tmp_path, "core", "admin:read")) as client:
        kept = await client.call_tool(
            "download_document",
            {"document_id": document, "save_dir": str(tmp_path), "save_as": "one.txt"},
        )

    assert report(attached)[1] == content
    zipped, nothing = report(saved)
    assert nothing is None
    assert zipped["filename"] == "both.zip"
    assert members((tmp_path / "both.zip").read_bytes()) == [content]
    one, none = report(kept)
    assert none is None
    assert one["filename"] == "one.txt"
    assert (tmp_path / "one.txt").read_bytes() == content
    assert sorted(path.name for path in tmp_path.iterdir()) == ["both.zip", "one.txt"]  # noqa: ASYNC240 -- the test's own


# --- prompts


async def prompts(server: FastMCP) -> set[str]:
    async with Client(server) as client:
        return {prompt.name for prompt in await client.list_prompts()}


@pytest.mark.decision("decision-97")
@pytest.mark.contract(SEARCH)
async def test_prompts_that_need_a_hidden_tool_are_not_offered_and_the_others_work(
    backend: Backend,
) -> None:
    ports = backend.admin
    mixed = assemble(ports, server_settings(10.0, toolsets=["core", "mail:read", "bulk:read"]))
    reading = assemble(ports, server_settings(10.0, toolsets=["core:read", "bulk"]))

    async with Client(reading) as client:
        offered = {prompt.name for prompt in await client.list_prompts()}
        tools = {tool.name for tool in await client.list_tools()}
        rendered = await client.get_prompt("find_document", {"description": "the acme invoice"})
        searched = await client.call_tool("search_documents", {"title_contains": PUBLIC})
        hidden: dict[str, str] = {}
        for name in PROMPTS - {"find_document"}:
            with pytest.raises(MCPError) as raised:
                _ = await client.get_prompt(
                    name, {"year": "2025"} if name == "annual_review" else {}
                )
            hidden[name] = str(raised.value)

    assert await prompts(mixed) == PROMPTS
    assert offered == {"find_document"}
    named = {"list_taxonomy", "search_documents", "get_document", "get_document_content"}
    assert named <= tools
    assert {"create_taxonomy_item", "update_document", "delete_taxonomy_item"}.isdisjoint(tools)
    assert "the acme invoice" in str(rendered.messages)
    assert searched.structured_content is not None
    rows = cast("list[Json]", searched.structured_content["documents"])
    assert [row["title"] for row in rows] == [PUBLIC]
    assert all("Unknown prompt" in message for message in hidden.values()), hidden


# --- a wrong selection

TASK_TOOLS = sorted(tool for tool, toolset in TOOL_TOOLSETS.items() if toolset == "tasks")
EVERY_TOOLSET = sorted({*TOOL_TOOLSETS.values()} - {"mail"})
# What is written, what the message says, and the selection that follows the message.
WRONG = [
    ((["core", "mail:ro"], ()), "Did you mean mail:read?", (["core", "mail:read"], (), False)),
    ((["cor:read"], ()), "Did you mean core:read?", (["core:read"], (), False)),
    ((["all:read"], ()), "PAPERLESS_MCP_READ_ONLY=true", (["all"], (), True)),
    ((["core", "core:read"], ()), "both with and without :read: core.", (["core"], (), False)),
    ((["tasks:read"], TASK_TOOLS), NO_TOOLS, (["tasks:read"], ["get_system_report"], False)),
    (
        (["core"], ["get_documnet"]),
        "Did you mean get_document?",
        (["core"], ["get_document"], False),
    ),
]


def recording(
    ports: Ports, built: list[PaperlessClient]
) -> Callable[[PaperlessClient], ServerPorts]:
    """The ports of `ports` for the server, noting each start that builds them."""

    def build(client: PaperlessClient) -> ServerPorts:
        built.append(client)
        same = {field.name: getattr(ports, field.name) for field in fields(ServerPorts)}
        return ServerPorts(**same)  # pyright: ignore[reportAny] -- by name

    return build


@pytest.mark.decision("decision-97")
@pytest.mark.contract("InstanceReader.get_overview")
@pytest.mark.parametrize(("written", "says", "fixed"), WRONG)
async def test_a_wrong_selection_stops_the_server_and_what_it_says_starts_one(
    backend: Backend,
    written: tuple[list[str], Sequence[str]],
    says: str,
    fixed: tuple[list[str], Sequence[str], bool],
) -> None:
    built: list[PaperlessClient] = []
    toolsets, disabled = written

    with pytest.raises(InvalidConfiguration) as raised:
        _ = create_server(
            paperless_settings(),
            server_settings(10.0, toolsets=toolsets, disabled_tools=disabled),
            ports=recording(backend.admin, built),
        )
    toolsets, disabled, read_only = fixed
    server = create_server(
        paperless_settings(),
        server_settings(10.0, toolsets=toolsets, disabled_tools=disabled, read_only=read_only),
        ports=recording(backend.admin, built),
    )
    async with Client(server) as client:
        overview = await client.call_tool("get_instance_overview", raise_on_error=False)
        offered = {tool.name for tool in await client.list_tools()}

    assert says in raised.value.message
    assert len(built) == 1  # only the selection that follows the message reached the ports
    assert offered
    if "get_instance_overview" in offered:
        assert overview.structured_content is not None
        assert overview.structured_content["paperless_version"] == backend.expected_version


@pytest.mark.decision("decision-97")
@pytest.mark.contract("MailReader.list_mail_rules")
async def test_all_beside_another_entry_is_refused_and_every_toolset_listed_is_not(
    backend: Backend,
) -> None:
    with pytest.raises(ValidationError, match="list every toolset"):
        _ = server_settings(10.0, toolsets=["all", "mail:read"])

    listed = server_settings(10.0, toolsets=[*EVERY_TOOLSET, "mail:read"])
    async with Client(assemble(backend.admin, listed)) as client:
        rules = await client.call_tool("list_mail_rules")
        offered = {tool.name for tool in await client.list_tools()}

    assert not rules.is_error
    assert "delete_mail_rule" not in offered
    assert "delete_taxonomy_item" in offered
