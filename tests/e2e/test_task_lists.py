"""The tasks toolset through the assembled server on the E2E Paperless.

The tasks run are sanity checks, which change nothing, and with confirm the two that Paperless
also starts by hand.
"""

import itertools
import re
import uuid
from dataclasses import dataclass
from datetime import datetime
from typing import TYPE_CHECKING, cast

import httpx2
import pytest
from contract.conftest import delete_and_empty_trash
from fastmcp import Client
from harness import paperless_settings, server_settings

from e2e.helpers import client, consume, consume_text, num, obj, parse, results, settled
from mcp_server_paperless.server import create_server

if TYPE_CHECKING:
    from collections.abc import Iterator

    from fastmcp import FastMCP
    from fastmcp.client.transports import FastMCPTransport

    from e2e.helpers import Json, Stack

pytestmark = [
    pytest.mark.e2e,
    pytest.mark.anyio,
    pytest.mark.decision("decision-26"),
    pytest.mark.decision("decision-93"),
    pytest.mark.decision("decision-94"),
]

PREFIX = "plmcp89-"


def server(stack: Stack, token: str | None = None, *toolsets: str) -> FastMCP:
    settings = server_settings(toolsets=list(toolsets or ("core", "tasks")))
    return create_server(paperless_settings(stack.base_url, token or stack.admin_token), settings)


async def run(stack: Stack, tool: str, token: str | None = None, **arguments: object) -> Json:
    async with Client(server(stack, token)) as client:
        result = await client.call_tool(tool, arguments)
    assert result.structured_content is not None
    return result.structured_content


async def refused(stack: Stack, tool: str, token: str | None = None, **arguments: object) -> str:
    async with Client(server(stack, token)) as client:
        result = await client.call_tool(tool, arguments, raise_on_error=False)
    assert result.is_error
    return str(result.content)


def expected(text: str) -> str:
    """The value a preview says confirms it."""
    found = re.search(r"expected=([0-9-]+)", text)
    assert found, text
    return found[1]


def tasks(listed: Json) -> dict[str, Json]:
    return {str(row["task_id"]): row for row in cast("list[Json]", listed["tasks"])}


async def test_admin_has_no_task_tools_and_tasks_has_no_user_tools(stack: Stack) -> None:
    names = {"list_tasks", "acknowledge_tasks", "run_task"}
    async with Client(server(stack, None, "admin")) as client:
        administration = {tool.name for tool in await client.list_tools()}
    async with Client(server(stack, None, "tasks")) as client:
        offered = {tool.name for tool in await client.list_tools()}

    assert names.isdisjoint(administration)
    assert "get_user" in administration
    assert names <= offered
    assert "get_user" not in offered


async def test_a_failed_upload_is_found_by_every_filter(stack: Stack) -> None:
    title = f"{PREFIX}{uuid.uuid4().hex}"
    task_id, document = consume(stack.admin, title, b"%PDF-1.4 broken")
    assert document is None
    [wire] = results(stack.admin.get("/api/tasks/", params={"task_id": task_id}))
    me = obj(obj(parse(stack.admin.get("/api/ui_settings/")))["user"])
    created = datetime.fromisoformat(str(wire["date_created"])).isoformat()
    mine: Json = {"name": title}

    matching: list[Json] = [
        {"state": "failure"},
        {"state": ["failure", "revoked"], "is_complete": True},
        {"task_type": "consume_file", "trigger_source": ["api_upload", "web_ui"]},
        {"acknowledged": False, "owner": me["username"]},
        {"owner": me["id"], "result": f"{title}.pdf"},
        {"created_from": created, "created_to": created},
        {"ordering": "-finished"},
    ]
    for arguments in matching:
        found = tasks(await run(stack, "list_tasks", None, **mine, **arguments))
        assert set(found) == {task_id}, arguments
        assert (found[task_id]["file_name"], found[task_id]["owner"]) == (f"{title}.pdf", me["id"])
    others: list[Json] = [
        {"state": "success"},
        {"is_complete": False},
        {"trigger_source": "scheduled"},
        {"acknowledged": True},
    ]
    for arguments in others:
        assert (await run(stack, "list_tasks", None, **mine, **arguments))["count"] == 0, arguments


async def test_a_sanity_check_is_run_listed_and_acknowledged(stack: Stack) -> None:
    started = await run(stack, "run_task", task_type="sanity_check")

    found = None
    for page in range(1, 6):
        listed = await run(
            stack,
            "list_tasks",
            task_type="sanity_check",
            acknowledged=False,
            page=page,
            page_size=100,
        )
        found = next(
            (t for t in cast("list[Json]", listed["tasks"]) if t["task_id"] == started["task_id"]),
            None,
        )
        if found or listed["next_page"] is None:
            break
    assert found is not None
    acknowledged = await run(stack, "acknowledge_tasks", task_ids=[found["id"]])
    assert acknowledged["acknowledged"] == 1


async def test_retraining_is_refused_without_confirm_and_nothing_starts(stack: Stack) -> None:
    before = num(
        (await run(stack, "list_tasks", task_type="train_classifier", page_size=1))["count"]
    )

    text = await refused(stack, "run_task", task_type="train_classifier")

    assert "train the classifier again" in text
    after = num(
        (await run(stack, "list_tasks", task_type="train_classifier", page_size=1))["count"]
    )
    assert after == before


async def test_a_user_without_the_permissions_gets_hints(stack: Stack) -> None:
    listing = await refused(stack, "list_tasks", token=stack.reader_token)
    starting = await refused(stack, "run_task", token=stack.reader_token, task_type="sanity_check")

    assert "view_paperlesstask" in listing
    assert "Only a superuser may start tasks." in starting


async def test_the_overview_counts_a_failed_upload(stack: Stack) -> None:
    title = f"{PREFIX}{uuid.uuid4().hex}"
    task_id, _ = consume(stack.admin, title, b"%PDF-1.4 broken")

    mine = await run(stack, "get_task_overview", None, name=title, days=1)
    everything = await run(stack, "get_task_overview")

    assert cast("Json", mine["counts"]) == {
        "total": 1,
        "needs_attention": 1,
        "in_progress": 0,
        "completed": 0,
    }
    assert (mine["days"], mine["by_type_of"], mine["unavailable"]) == (1, "every_user", [])
    by_type = {str(s["task_type"]): s for s in cast("list[Json]", everything["by_type"])}
    assert num(by_type["consume_file"]["failure"]) >= 1
    assert task_id not in {row["task_id"] for row in cast("list[Json]", everything["active"])}
    assert num(cast("Json", everything["counts"])["total"]) >= 1


async def test_all_tasks_are_acknowledged_after_a_preview(stack: Stack) -> None:
    title = f"{PREFIX}{uuid.uuid4().hex}"
    _ = consume(stack.admin, title, b"%PDF-1.4 broken")

    text = await refused(stack, "acknowledge_tasks", all_unacknowledged=True)
    shown = await run(stack, "acknowledge_tasks", all_unacknowledged=True, dry_run=True)
    before = await run(stack, "list_tasks", None, name=title, acknowledged=False)
    alone = await refused(stack, "acknowledge_tasks", all_unacknowledged=True, confirm=True)
    done: Json = {}
    for _ in range(5):  # a task of Paperless's schedule can come in between
        value = expected(await refused(stack, "acknowledge_tasks", all_unacknowledged=True))
        arguments: Json = {"all_unacknowledged": True, "confirm": True, "expected": value}
        async with Client(server(stack)) as client:
            result = await client.call_tool("acknowledge_tasks", arguments, raise_on_error=False)
        if not result.is_error:
            done = cast("Json", result.structured_content)
            break
    after = await run(stack, "list_tasks", None, name=title, acknowledged=True)

    assert f"{title}.pdf"[:40] in text
    assert "cannot be taken back" in text
    assert "cannot be taken back" in alone
    assert expected(text)
    assert (shown["dry_run"], before["count"]) == (True, 1)
    assert num(done["acknowledged"]) >= 1
    assert after["count"] == 1


async def test_the_value_of_a_preview_is_stale_after_another_failure(stack: Stack) -> None:
    first, second = (f"{PREFIX}{uuid.uuid4().hex}" for _ in range(2))
    _ = consume(stack.admin, first, b"%PDF-1.4 broken")
    value = expected(await refused(stack, "acknowledge_tasks", all_unacknowledged=True))
    _ = consume(stack.admin, second, b"%PDF-1.4 broken")

    text = await refused(
        stack, "acknowledge_tasks", all_unacknowledged=True, confirm=True, expected=value
    )

    assert expected(text) != value
    for title in (first, second):
        left = await run(stack, "list_tasks", None, name=title, acknowledged=False)
        assert left["count"] == 1


@pytest.mark.parametrize("kind", ["sanity_check", "train_classifier", "llm_index"])
async def test_every_type_paperless_starts_by_hand_is_started(stack: Stack, kind: str) -> None:
    started = await run(stack, "run_task", task_type=kind, confirm=True)

    ended = await run(stack, "get_task", task_id=started["task_id"], wait_seconds=60)

    assert (ended["task_type"], ended["state"]) == (kind, "success")


@pytest.mark.decision("decision-95")
async def test_the_system_report_follows_the_rights_of_the_user(stack: Stack) -> None:
    report = await run(stack, "get_system_report")
    restricted = await run(stack, "get_system_report", token=stack.reader_token)

    status = cast("Json", report["status"])
    assert cast("Json", status["database"])["type"] == "sqlite"
    assert cast("Json", status["redis"])["address"] == "redis://broker:6379"
    assert num(cast("Json", report["statistics"])["characters"]) > 0
    assert restricted["status"] is None


@pytest.mark.decision("decision-105")
async def test_the_system_report_says_that_the_update_check_is_switched_off(
    stack: Stack,
) -> None:
    report = await run(stack, "get_system_report", check_for_update=True)
    plain = await run(stack, "get_system_report")

    update = cast("Json", report["update"])
    assert (update["newest_release"], update["update_available"]) == (None, None)
    assert "switched off" in str(update["note"])
    assert plain["update"] is None


@pytest.mark.decision("decision-95")
async def test_a_history_of_sixty_changes_is_read_page_by_page(stack: Stack) -> None:
    document = consume_text(stack.admin, f"{PREFIX}{uuid.uuid4().hex}")
    try:
        for number in range(60):
            _ = stack.admin.patch(
                f"/api/documents/{document}/", json={"content": f"corrected words {number}"}
            ).raise_for_status()
        entries: list[Json] = []
        history: Json = {}
        page: object = 1
        pages = 0
        while page is not None:
            read = await run(
                stack,
                "get_document",
                None,
                document_id=document,
                include=["history"],
                history_page=page,
            )
            history = cast("Json", read["history"])
            entries += cast("list[Json]", history["entries"])
            page, pages = history["next_page"], pages + 1
        past = await refused(
            stack, "get_document", document_id=document, include=["history"], history_page=pages + 1
        )
    finally:
        delete_and_empty_trash(stack, [document])

    assert pages == 2
    assert len({entry["id"] for entry in entries}) == len(entries) == history["total"]
    assert len(entries) >= 60
    assert "corrected words" not in repr(entries)
    assert f"The last page is {pages}." in past


# --- the filters, the orderings, the refused types and a user who is not staff (PLMCP-120)


@dataclass(frozen=True)
class Made:
    """The Celery ids of a successful and a failed upload and a sanity check, made in this order."""

    good: str
    bad: str
    check: str
    document: int  # what the good upload made


@dataclass(frozen=True)
class Trio:
    """The three tasks as list_tasks shows them."""

    good: Json
    bad: Json
    check: Json
    document: int

    @property
    def ids(self) -> set[str]:
        return {str(row["task_id"]) for row in (self.good, self.bad, self.check)}


@pytest.fixture
def made(stack: Stack) -> Iterator[Made]:
    """Three ended tasks of their own; teardown acknowledges them and deletes the document."""
    good_title, bad_title = (f"{PREFIX}{uuid.uuid4().hex}" for _ in range(2))
    good, document = consume(
        stack.admin,
        good_title,
        f"{good_title} plain text for a task".encode(),
        filename=f"{good_title}.txt",
        mime_type="text/plain",
    )
    assert document is not None
    try:
        bad, _ = consume(stack.admin, bad_title, b"%PDF-1.4 broken")
        started = stack.admin.post("/api/tasks/run/", json={"task_type": "sanity_check"})
        check = str(obj(parse(started.raise_for_status()))["task_id"])
        _ = settled(stack.admin, check, "the sanity check")
        yield Made(good, bad, check, document)
        rows = [
            num(row["id"])
            for task_id in (good, bad, check)
            for row in results(stack.admin.get("/api/tasks/", params={"task_id": task_id}))
        ]
        _ = stack.admin.post(
            "/api/tasks/acknowledge/", json={"tasks": rows, "all": False}
        ).raise_for_status()
    finally:
        delete_and_empty_trash(stack, [document])


async def read_back(stack: Stack, made: Made) -> Trio:
    """The three tasks, read with list_tasks."""
    everything = tasks(await run(stack, "list_tasks", page_size=100))
    return Trio(everything[made.good], everything[made.bad], everything[made.check], made.document)


async def listed_ids(mcp: Client[FastMCPTransport], **arguments: object) -> list[str]:
    """The Celery ids of the first page of 100, in the order of the list."""
    result = await mcp.call_tool("list_tasks", {"page_size": 100, **arguments})
    assert result.structured_content is not None
    return [str(row["task_id"]) for row in cast("list[Json]", result.structured_content["tasks"])]


async def test_each_filter_keeps_what_matches_and_leaves_out_the_rest(
    stack: Stack, made: Made
) -> None:
    trio = await read_back(stack, made)
    good, bad, check = (str(row["task_id"]) for row in (trio.good, trio.bad, trio.check))
    me = obj(obj(parse(stack.admin.get("/api/ui_settings/")))["user"])
    failure = str(trio.bad["message"] or "")
    every = {good, bad, check}
    # Only the tasks since the first one of the test, so that a page of 100 holds all of them.
    since: Json = {"created_from": trio.good["created"]}
    cases: list[tuple[Json, set[str], set[str]]] = [
        ({"state": "failure"}, {bad}, {good, check}),
        ({"state": ["failure", "success"]}, every, set()),
        ({"state": "revoked"}, set(), every),
        ({"task_type": "sanity_check"}, {check}, {good, bad}),
        ({"task_type": ["sanity_check", "consume_file"]}, every, set()),
        ({"trigger_source": "manual"}, {check}, {good, bad}),
        ({"trigger_source": ["api_upload", "manual"]}, every, set()),
        ({"is_complete": True}, every, set()),
        ({"is_complete": False}, set(), every),
        ({"acknowledged": False}, every, set()),
        ({"acknowledged": True}, set(), every),
        ({"owner": me["username"]}, {good, bad}, {check}),
        ({"owner": me["id"]}, {good, bad}, {check}),
        ({"name": trio.good["file_name"]}, {good}, {bad, check}),
        ({"name": "Sanity Che"}, {check}, {good, bad}),  # the words for the type
        ({"result": failure[:20]}, {bad}, {good, check}),
        # The digits can be part of the other error, which names a random file.
        ({"result": str(trio.document)}, {good}, {check}),
        ({"created_from": trio.check["created"]}, {check}, {good, bad}),
        ({"created_to": trio.good["created"]}, {good}, {bad, check}),
    ]
    async with Client(server(stack)) as mcp:
        for arguments, kept, left_out in cases:
            found = set(await listed_ids(mcp, **{**since, **arguments}))
            assert kept <= found, arguments
            assert left_out.isdisjoint(found), arguments
        done = await mcp.call_tool("acknowledge_tasks", {"task_ids": [trio.check["id"]]})
        seen = set(await listed_ids(mcp, **since, acknowledged=True))

    assert failure
    assert done.structured_content is not None
    assert done.structured_content["acknowledged"] == 1
    assert check in seen
    assert {good, bad}.isdisjoint(seen)


# Every ordering but -finished, which test_a_failed_upload_is_found_by_every_filter takes.
ORDERINGS = [
    *("created", "-created", "finished", "state", "-state", "task_type", "-task_type"),
    *("duration_seconds", "-duration_seconds", "wait_time_seconds", "-wait_time_seconds"),
]
# The fields in which the three tasks of the test differ for sure.
DIFFERING = {"created", "finished", "state", "task_type"}


def sort_key(row: Json, field: str) -> object:
    """The value a row is sorted by; times as times, however their zone is written."""
    value = row[field]
    if field in {"created", "finished"} and value is not None:
        return datetime.fromisoformat(str(value))
    return value


def assert_sorted(rows: list[Json], ordering: str) -> None:
    """The rows come in the order of the field, equal ones newest first."""
    field, descending = ordering.removeprefix("-"), ordering.startswith("-")
    values = [sort_key(row, field) for row in rows]
    shown = cast("list[float]", [value for value in values if value is not None])
    assert shown == sorted(shown, reverse=descending), ordering
    if field in DIFFERING:
        assert len(set(shown)) >= 2, ordering
    # Where the tasks without the value come is the database's choice, but they come together.
    empty = [index for index, value in enumerate(values) if value is None]
    ends = (list(range(len(empty))), list(range(len(values) - len(empty), len(values))))
    assert empty in ends, ordering
    for before, after in itertools.pairwise(rows):
        if sort_key(before, field) == sort_key(after, field):
            first, then = sort_key(before, "created"), sort_key(after, "created")
            assert cast("datetime", first) >= cast("datetime", then), ordering


async def test_every_ordering_sorts_the_tasks_by_its_field(stack: Stack, made: Made) -> None:
    trio = await read_back(stack, made)
    listed: dict[str, list[Json]] = {}
    async with Client(server(stack)) as mcp:
        for ordering in ORDERINGS:
            arguments: Json = {
                "created_from": trio.good["created"],
                "ordering": ordering,
                "page_size": 100,
            }
            result = await mcp.call_tool("list_tasks", arguments)
            assert result.structured_content is not None
            listed[ordering] = cast("list[Json]", result.structured_content["tasks"])

    for ordering, rows in listed.items():
        assert trio.ids <= {str(row["task_id"]) for row in rows}, ordering
        assert_sorted(rows, ordering)


# The types Paperless lists but answers 400 to when asked to start one (docs/api-coverage.toml).
NOT_RUNNABLE = [
    *("apply_ai_suggestions", "build_share_link", "bulk_delete", "bulk_update"),
    *("check_workflows", "consume_file", "empty_trash", "index_optimize", "mail_fetch"),
    "reprocess_document",
]


async def test_the_types_paperless_does_not_start_by_hand_are_refused(stack: Stack) -> None:
    manual: Json = {"task_type": NOT_RUNNABLE, "trigger_source": "manual", "page_size": 1}
    before = num((await run(stack, "list_tasks", None, **manual))["count"])

    texts = {
        kind: await refused(stack, "run_task", task_type=kind, confirm=True)
        for kind in NOT_RUNNABLE
    }

    for kind, text in texts.items():
        assert "Input should be 'train_classifier', 'sanity_check' or 'llm_index'" in text, kind
        assert repr(kind) in text, kind
    assert num((await run(stack, "list_tasks", None, **manual))["count"]) == before


@dataclass(frozen=True)
class Member:
    """A user who is not staff, with an API client and an API token of its own."""

    id: int
    api: httpx2.Client
    token: str


@pytest.fixture
def member(stack: Stack) -> Iterator[Member]:
    """A user who may upload, view and acknowledge tasks, and nothing else; deleted afterwards."""
    name, password = f"{PREFIX}{uuid.uuid4().hex[:12]}", f"pw-{uuid.uuid4().hex}"
    permissions = ["view_uisettings", "add_document", "view_paperlesstask", "change_paperlesstask"]
    body = {"username": name, "password": password, "user_permissions": permissions}
    number = num(obj(parse(stack.admin.post("/api/users/", json=body).raise_for_status()))["id"])
    try:
        # Basic auth, not /api/token/: that endpoint is throttled.
        with httpx2.Client(
            base_url=stack.base_url,
            auth=(name, password),
            headers={"Accept": "application/json; version=10"},
        ) as signed_in:
            issued = signed_in.post("/api/profile/generate_auth_token/").raise_for_status()
        token = str(parse(issued))
        with client(token) as api:
            yield Member(number, api, token)
    finally:
        _ = stack.admin.delete(f"/api/users/{number}/")


async def test_a_user_who_is_not_staff_acknowledges_all_of_own_tasks_only(
    stack: Stack, member: Member
) -> None:
    theirs, mine = (f"{PREFIX}{uuid.uuid4().hex}" for _ in range(2))
    _ = consume(stack.admin, theirs, b"%PDF-1.4 broken")
    _ = consume(member.api, mine, b"%PDF-1.4 broken")
    [other] = cast("list[Json]", (await run(stack, "list_tasks", name=theirs))["tasks"])
    staff = obj(parse(stack.admin.get(f"/api/users/{member.id}/")))["is_staff"]
    try:
        text = await refused(stack, "acknowledge_tasks", member.token, all_unacknowledged=True)
        done: Json = {}
        for _ in range(5):  # a task of Paperless's schedule can come in between
            preview = await refused(
                stack, "acknowledge_tasks", member.token, all_unacknowledged=True
            )
            arguments: Json = {
                "all_unacknowledged": True,
                "confirm": True,
                "expected": expected(preview),
            }
            async with Client(server(stack, member.token)) as mcp:
                result = await mcp.call_tool("acknowledge_tasks", arguments, raise_on_error=False)
            if not result.is_error:
                done = cast("Json", result.structured_content)
                break
        own = await run(stack, "list_tasks", None, name=mine, acknowledged=True)
        left = await run(stack, "list_tasks", None, name=theirs, acknowledged=False)
    finally:
        _ = await run(stack, "acknowledge_tasks", task_ids=[other["id"]])

    assert staff is False
    assert f"{mine}.pdf"[:40] in text
    assert theirs not in text
    assert "not yours" not in text  # what a staff user is told of other users' tasks
    assert num(done["acknowledged"]) >= 1
    assert (own["count"], left["count"]) == (1, 1)
