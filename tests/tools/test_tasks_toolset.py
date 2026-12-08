"""The tasks toolset through the in-memory client on the seeded fake (PLMCP-89)."""

from datetime import UTC, datetime, timedelta
from typing import Literal, cast, get_args

import pytest
from confirmation import YES, answering
from fakes.paperless import FakePaperless, FakeState, FakeTask, FakeUser, seeded
from fastmcp import Client
from harness import serve

from mcp_server_paperless.domain.instance import SWITCHED_OFF
from mcp_server_paperless.domain.task_lists import RunnableTask, TaskOrdering, TaskType
from mcp_server_paperless.server import CATALOGUE
from mcp_server_paperless.services.batch_uploads import UNKNOWN
from mcp_server_paperless.tools import bulk_stdio as stdio

pytestmark = [
    pytest.mark.anyio,
    pytest.mark.decision("decision-4"),
    pytest.mark.decision("decision-26"),
    pytest.mark.decision("decision-93"),
    pytest.mark.decision("decision-94"),
]

type Json = dict[str, object]

READS = {"list_tasks", "get_task_overview", "get_system_report"}
TOOLS = READS | {"acknowledge_tasks", "run_task"}


def fake(
    state: FakeState | None = None, *, writes: bool = True, user: str = "admin"
) -> FakePaperless:
    return FakePaperless(state or seeded(), user=user, allow_writes=writes)


async def call(source: FakePaperless, tool: str, **arguments: object) -> Json:
    async with Client(serve(source, toolsets=["tasks"])) as client:
        result = await client.call_tool(tool, arguments)
    assert result.structured_content is not None
    return result.structured_content


async def refusal(source: FakePaperless, tool: str, **arguments: object) -> str:
    async with Client(serve(source, toolsets=["tasks"])) as client:
        result = await client.call_tool(tool, arguments, raise_on_error=False)
    assert result.is_error
    return str(result.content)


async def offered(*toolsets: str, read_only: bool = False) -> set[str]:
    async with Client(serve(fake(), toolsets=list(toolsets), read_only=read_only)) as client:
        return {tool.name for tool in await client.list_tools()}


async def test_the_toolset_offers_the_task_tools_and_admin_no_longer_does() -> None:
    assert await offered("tasks") == TOOLS
    assert await offered("tasks", read_only=True) == READS
    assert TOOLS.isdisjoint(await offered("admin"))


async def test_the_toolset_is_not_in_the_default_profile() -> None:
    async with Client(serve(fake())) as client:
        assert TOOLS.isdisjoint({tool.name for tool in await client.list_tools()})


def test_the_summaries_of_both_toolsets_say_what_they_are_for() -> None:
    assert CATALOGUE.summaries["tasks"] == "background tasks"
    assert CATALOGUE.summaries["admin"] == "users, groups, settings, logs"


async def test_tasks_are_run_listed_and_acknowledged() -> None:
    state = seeded()
    started = await call(fake(state), "run_task", task_type="sanity_check")

    listed = await call(fake(state), "list_tasks", task_type="sanity_check")
    [row] = cast("list[Json]", listed["tasks"])
    done = await call(fake(state), "acknowledge_tasks", task_ids=[row["id"]])

    assert row["task_id"] == started["task_id"]
    assert done["acknowledged"] == 1


async def test_retraining_needs_confirm() -> None:
    text = await refusal(fake(writes=False), "run_task", task_type="train_classifier")

    assert "train the classifier again" in text


async def test_every_filter_is_an_argument_and_one_value_or_a_list_works() -> None:
    state = seeded()
    at = datetime(2026, 11, 17, 8, tzinfo=UTC)
    state.tasks = [
        FakeTask(id=1, task_id="u1", created=at, status="failure", file_name="a.pdf", owner=2),
        FakeTask(id=2, task_id="u2", created=at, status="revoked", task_type="mail_fetch"),
        FakeTask(id=3, task_id="u3", created=at, status="success", trigger_source="manual"),
    ]
    for arguments, ids in (
        ({"state": "failure"}, [1]),
        ({"state": ["failure", "revoked"]}, [2, 1]),
        ({"task_type": ["mail_fetch"]}, [2]),
        ({"trigger_source": ["api_upload"], "is_complete": True}, [2, 1]),
        ({"owner": "admin"}, [1]),
        ({"name": "A.PDF"}, [1]),
        ({"created_from": "2026-11-17T09:00:00+01:00"}, [3, 2, 1]),
        ({"created_to": "2026-11-17T07:59:59Z"}, []),
        ({"ordering": "state"}, [1, 2, 3]),
    ):
        listed = await call(fake(state), "list_tasks", **arguments)
        assert [row["id"] for row in cast("list[Json]", listed["tasks"])] == ids, arguments


@pytest.mark.parametrize(
    "arguments",
    [
        {"state": "done"},
        {"state": []},
        {"task_type": ["nope"]},
        {"trigger_source": "cron"},
        {"ordering": "owner"},
        {"created_from": "2026-11-17T09:00:00"},
        {"created_to": "yesterday"},
        {"name": ""},
        {"result": "  "},
    ],
)
async def test_what_paperless_does_not_take_is_refused_before_it_is_asked(
    arguments: Json,
) -> None:
    async with Client(serve(fake(), toolsets=["tasks"])) as client:
        result = await client.call_tool("list_tasks", arguments, raise_on_error=False)

    assert result.is_error


async def test_a_user_without_the_permission_gets_a_hint() -> None:
    reader = fake(user="e2e-reader")

    assert "view_paperlesstask" in await refusal(reader, "list_tasks")
    assert "Only a superuser" in await refusal(reader, "run_task", task_type="sanity_check")


@pytest.mark.parametrize("told", [UNKNOWN, (stdio.upload_documents.__doc__ or "")])
def test_what_points_to_the_task_list_names_its_toolset(told: str) -> None:
    assert "list_tasks (tasks toolset)" in " ".join(told.split())


def ids(listed: Json) -> list[int]:
    return [cast("int", row["id"]) for row in cast("list[Json]", listed["tasks"])]


def at(hour: int, minute: int = 0) -> datetime:
    return datetime(2026, 11, 17, hour, minute, tzinfo=UTC)


# Four ended tasks whose every field puts them in another order; equal ones come newest first.
SORTED = [
    FakeTask(
        id=1,
        task_id="u1",
        created=at(10),
        finished=at(13, 30),
        status="success",
        task_type="mail_fetch",
        duration_seconds=30,
        wait_time_seconds=1,
    ),
    FakeTask(
        id=2,
        task_id="u2",
        created=at(11),
        finished=at(13, 10),
        status="failure",
        duration_seconds=5,
        wait_time_seconds=2,
    ),
    FakeTask(
        id=3,
        task_id="u3",
        created=at(12),
        finished=at(13, 20),
        status="revoked",
        task_type="sanity_check",
        duration_seconds=60,
        wait_time_seconds=8,
    ),
    FakeTask(
        id=4,
        task_id="u4",
        created=at(13),
        finished=at(13, 40),
        status="failure",
        duration_seconds=45,
        wait_time_seconds=4,
    ),
]
ORDERS: dict[TaskOrdering, list[int]] = {
    "created": [1, 2, 3, 4],
    "-created": [4, 3, 2, 1],
    "finished": [2, 3, 1, 4],
    "-finished": [4, 1, 3, 2],
    "state": [4, 2, 3, 1],
    "-state": [1, 3, 4, 2],
    "task_type": [4, 2, 1, 3],
    "-task_type": [3, 1, 4, 2],
    "duration_seconds": [2, 1, 4, 3],
    "-duration_seconds": [3, 4, 1, 2],
    "wait_time_seconds": [1, 2, 4, 3],
    "-wait_time_seconds": [3, 4, 2, 1],
}


def test_every_ordering_is_seeded_to_give_an_order_of_its_own() -> None:
    assert set(ORDERS) == set(get_args(cast("object", TaskOrdering.__value__)))
    assert len({tuple(order) for order in ORDERS.values()}) == len(ORDERS)


@pytest.mark.parametrize(("ordering", "expected"), ORDERS.items())
async def test_each_ordering_sorts_the_tasks(ordering: TaskOrdering, expected: list[int]) -> None:
    state = seeded()
    state.tasks = list(SORTED)

    listed = await call(fake(state, writes=False), "list_tasks", ordering=ordering)

    assert ids(listed) == expected


async def test_without_an_ordering_the_newest_come_first() -> None:
    state = seeded()
    state.tasks = list(SORTED)

    listed = await call(fake(state, writes=False), "list_tasks")

    assert ids(listed) == ORDERS["-created"]


async def test_the_filters_acknowledged_result_and_is_complete_choose_the_tasks() -> None:
    state = seeded()
    state.tasks = [
        FakeTask(id=1, task_id="u1", status="failure", message="OCR failed", acknowledged=True),
        FakeTask(id=2, task_id="u2", status="failure", message="x", duplicate_of=7),
        FakeTask(id=3, task_id="u3", status="success", document_ids=(12,)),
        FakeTask(id=4, task_id="u4", status="started"),
        FakeTask(id=5, task_id="u5", status="pending", acknowledged=True),
    ]
    for arguments, expected in (
        ({"acknowledged": True}, [5, 1]),
        ({"acknowledged": False}, [4, 3, 2]),
        ({"result": "ocr FAILED"}, [1]),
        ({"result": "12"}, [3]),
        ({"result": "7"}, [2]),
        ({"result": "duplicate"}, [2]),
        ({"result": "nothing like it"}, []),
        ({"is_complete": True}, [3, 2, 1]),
        ({"is_complete": False}, [5, 4]),
        ({"acknowledged": False, "is_complete": False}, [4]),
    ):
        listed = await call(fake(state, writes=False), "list_tasks", **arguments)
        assert ids(listed) == expected, arguments


# --- the overview and acknowledging all (PLMCP-89.2)


async def test_the_overview_is_read_only_and_takes_its_filters() -> None:
    state = seeded()
    at = datetime.now(UTC)
    state.tasks = [
        FakeTask(id=1, task_id="u1", created=at, status="failure", file_name="a.pdf", owner=2),
        FakeTask(
            id=2, task_id="u2", created=at, task_type="mail_fetch", trigger_source="scheduled"
        ),
    ]

    plain = await call(fake(state, writes=False), "get_task_overview")
    for arguments, total in (
        ({"task_type": "mail_fetch"}, 1),
        ({"trigger_source": ["scheduled", "manual"]}, 1),
        ({"owner": "admin", "acknowledged": False}, 1),
        ({"name": "a.pdf", "days": 7}, 1),
        ({"result": "nothing like it"}, 0),
        ({"created_from": "2126-01-01T00:00:00Z"}, 0),
        ({"created_to": "2020-01-01T00:00:00+01:00"}, 0),
    ):
        found = await call(fake(state), "get_task_overview", **arguments)
        assert cast("Json", found["counts"])["total"] == total, arguments

    assert cast("Json", plain["counts"]) == {
        "total": 2,
        "needs_attention": 1,
        "in_progress": 1,
        "completed": 0,
    }
    assert [row["id"] for row in cast("list[Json]", plain["active"])] == [2]
    assert plain["active_truncated"] is False
    assert plain["by_type_of"] == "every_user"
    for days in (0, 366):
        _ = await refusal(fake(state), "get_task_overview", days=days)


async def test_acknowledging_all_is_refused_until_confirmed_and_can_be_previewed() -> None:
    state = seeded()
    state.tasks = [FakeTask(id=1, task_id="u1", status="failure", file_name="a.pdf")]

    text = await refusal(fake(state, writes=False), "acknowledge_tasks", all_unacknowledged=True)
    shown = await call(
        fake(state, writes=False), "acknowledge_tasks", all_unacknowledged=True, dry_run=True
    )
    alone = await refusal(
        fake(state, writes=False), "acknowledge_tasks", all_unacknowledged=True, confirm=True
    )
    done = await call(
        fake(state),
        "acknowledge_tasks",
        all_unacknowledged=True,
        confirm=True,
        expected="1-1-0-0-1",
    )

    assert alone == text
    assert "confirm=true and expected=1-1-0-0-1 only once they agree" in text
    assert str(shown["message"]).endswith("Pass confirm=true and expected=1-1-0-0-1 to go ahead.")
    assert "cannot be taken back" in text
    assert "'a.pdf'" in text
    assert shown["dry_run"] is True
    assert done["acknowledged"] == 1
    assert state.tasks[0].acknowledged


async def test_ids_need_no_confirmation() -> None:
    state = seeded()
    state.tasks = [FakeTask(id=1, task_id="u1")]

    assert (await call(fake(state), "acknowledge_tasks", task_ids=[1]))["acknowledged"] == 1


async def test_run_task_says_what_paperless_starts_and_what_the_index_sends() -> None:
    async with Client(serve(fake(), toolsets=["tasks"])) as client:
        [tool] = [t for t in await client.list_tools() if t.name == "run_task"]
    text = " ".join((tool.description or "").split())

    assert "Paperless starts only these three by hand and one per call; call once per type" in text
    assert "new or changed" in text
    assert "rebuild" not in text


def when(value: object) -> datetime | None:
    return None if value is None else datetime.fromisoformat(str(value))


async def test_the_summary_by_type_counts_each_type_of_the_last_days() -> None:
    state, now = seeded(), datetime.now(UTC).replace(microsecond=0)
    permissions = frozenset({"view_paperlesstask", "view_uisettings"})
    state.users.append(FakeUser(id=9, username="viewer", permissions=permissions))
    ok, failed = now - timedelta(hours=3), now - timedelta(hours=2)
    state.tasks = [
        FakeTask(
            id=1,
            task_id="u1",
            status="success",
            created=ok,
            finished=ok + timedelta(seconds=3),
            duration_seconds=2,
            wait_time_seconds=1,
        ),
        FakeTask(
            id=2,
            task_id="u2",
            status="failure",
            created=failed,
            finished=failed + timedelta(seconds=7),
            duration_seconds=4,
            wait_time_seconds=3,
            owner=2,
        ),
        FakeTask(id=3, task_id="u3", status="revoked", created=now - timedelta(hours=1)),
        FakeTask(id=4, task_id="u4", task_type="mail_fetch", created=now - timedelta(minutes=5)),
        FakeTask(id=5, task_id="u5", task_type="sanity_check", created=now - timedelta(days=40)),
    ]

    shown = await call(fake(state, writes=False), "get_task_overview", task_type="mail_fetch")
    longer = await call(fake(state, writes=False), "get_task_overview", days=60)
    own = await call(fake(state, writes=False, user="viewer"), "get_task_overview")

    [uploads, mail] = cast("list[Json]", shown["by_type"])
    assert {**uploads, "last_run": None, "last_success": None, "last_failure": None} == {
        "task_type": "consume_file",
        "total": 3,
        "pending": 0,
        "success": 1,
        "failure": 1,
        "avg_duration_seconds": 3.0,
        "avg_wait_time_seconds": 2.0,
        "last_run": None,
        "last_success": None,
        "last_failure": None,
    }
    assert [when(uploads[key]) for key in ("last_run", "last_success", "last_failure")] == [
        now - timedelta(hours=1),
        ok + timedelta(seconds=3),
        failed + timedelta(seconds=7),
    ]
    assert {**mail, "last_run": None} == {
        "task_type": "mail_fetch",
        "total": 1,
        "pending": 1,
        "success": 0,
        "failure": 0,
        "avg_duration_seconds": None,
        "avg_wait_time_seconds": None,
        "last_run": None,
        "last_success": None,
        "last_failure": None,
    }
    assert when(mail["last_run"]) == now - timedelta(minutes=5)
    assert (shown["days"], shown["by_type_of"]) == (30, "every_user")
    assert cast("Json", shown["counts"])["total"] == 1
    assert [row["task_type"] for row in cast("list[Json]", longer["by_type"])] == [
        "consume_file",
        "mail_fetch",
        "sanity_check",
    ]
    assert longer["days"] == 60
    assert own["by_type_of"] == "own_and_unowned"
    assert [(row["task_type"], row["total"]) for row in cast("list[Json]", own["by_type"])] == [
        ("consume_file", 2),
        ("mail_fetch", 1),
    ]


async def test_a_user_who_is_not_staff_acknowledges_all_of_their_own_and_unowned_tasks() -> None:
    state = seeded()
    permissions = frozenset({"view_paperlesstask", "change_paperlesstask", "view_uisettings"})
    state.users.append(FakeUser(id=9, username="viewer", permissions=permissions))
    state.tasks = [
        FakeTask(id=1, task_id="u1", status="failure", file_name="admins.pdf", owner=2),
        FakeTask(id=2, task_id="u2", status="failure", file_name="mine.pdf", owner=9),
        FakeTask(id=3, task_id="u3", status="success"),
    ]

    text = await refusal(
        fake(state, writes=False, user="viewer"), "acknowledge_tasks", all_unacknowledged=True
    )
    done = await call(
        fake(state, user="viewer"),
        "acknowledge_tasks",
        all_unacknowledged=True,
        confirm=True,
        expected="2-1-0-1-3",
    )

    assert "mark all 2 tasks nobody acknowledged yet as seen" in text
    assert "1 failed or cancelled, 0 waiting or running, 1 completed" in text
    assert "1 of them belongs to nobody" in text
    assert "'mine.pdf'" in text
    assert "admins.pdf" not in text
    assert "confirm=true and expected=2-1-0-1-3" in text
    assert done["acknowledged"] == 2
    assert done["message"] == "Acknowledged 2 tasks (they no longer show as new)."
    assert [t.acknowledged for t in state.tasks] == [False, True, True]


# The task types Paperless lists but answers 400 for (docs/api-coverage.toml, decision-93).
REFUSED = sorted(
    set(get_args(cast("object", TaskType.__value__)))
    - set(get_args(cast("object", RunnableTask.__value__)))
)


def test_ten_task_types_cannot_be_started() -> None:
    assert len(REFUSED) == 10


@pytest.mark.parametrize("task_type", REFUSED)
async def test_a_type_paperless_cannot_start_is_refused_before_it_is_asked(task_type: str) -> None:
    source = fake()
    before = len(source.state.tasks)

    text = await refusal(source, "run_task", task_type=task_type, confirm=True)

    assert all(name in text for name in ("train_classifier", "sanity_check", "llm_index"))
    assert source.sent_writes == []
    assert len(source.state.tasks) == before


@pytest.mark.parametrize(
    ("task_type", "effect"),
    [("train_classifier", "train the classifier again"), ("llm_index", "update the AI index")],
)
async def test_retraining_and_the_ai_index_start_once_confirmed(
    task_type: RunnableTask, effect: str
) -> None:
    state = seeded()
    unconfirmed = fake(state)

    text = await refusal(unconfirmed, "run_task", task_type=task_type)
    confirmed = fake(state)
    started = await call(confirmed, "run_task", task_type=task_type, confirm=True)
    listed = await call(fake(state, writes=False), "list_tasks", task_type=task_type)

    assert effect in text
    assert unconfirmed.sent_writes == []
    assert confirmed.sent_writes == [("run_task", (task_type,), {})]
    assert started["task_type"] == task_type
    assert started["message"] == f"Started {task_type}; follow it with get_task(task_id)."
    [row] = cast("list[Json]", listed["tasks"])
    assert (row["task_id"], row["trigger_source"]) == (started["task_id"], "manual")


ALL: Json = {"all_unacknowledged": True}
WRONG: Json = {**ALL, "confirm": True, "expected": "9-9-9-9-9"}
RIGHT: Json = {**ALL, "confirm": True, "expected": "1-1-0-0-1"}


def one_failure() -> FakeState:
    state = seeded()
    state.tasks = [FakeTask(id=1, task_id="u1", status="failure", file_name="a.pdf")]
    return state


@pytest.mark.decision("decision-44")
@pytest.mark.parametrize("mode", ["auto", "legacy"])
@pytest.mark.parametrize("arguments", [ALL, {**ALL, "confirm": True}, WRONG])
async def test_a_client_with_dialogs_asks_where_the_value_does_not_confirm(
    mode: Literal["auto", "legacy"], arguments: Json
) -> None:
    state, seen = one_failure(), list[str]()
    served = serve(fake(state), toolsets=["tasks"])

    async with Client(
        served, mode=mode, elicitation_handler=answering("accept", YES, seen=seen)
    ) as client:
        done = await client.call_tool("acknowledge_tasks", arguments)

    assert done.structured_content is not None
    assert done.structured_content["acknowledged"] == 1
    assert len(seen) == 1
    assert "expected" not in seen[0]


@pytest.mark.decision("decision-44")
@pytest.mark.parametrize("mode", ["auto", "legacy"])
async def test_a_client_with_dialogs_is_not_asked_where_the_value_confirms(
    mode: Literal["auto", "legacy"],
) -> None:
    state, seen = one_failure(), list[str]()
    served = serve(fake(state), toolsets=["tasks"])

    async with Client(served, mode=mode, elicitation_handler=answering("decline", seen=seen)) as c:
        done = await c.call_tool("acknowledge_tasks", RIGHT)

    assert done.structured_content is not None
    assert (done.structured_content["acknowledged"], seen) == (1, [])


@pytest.mark.decision("decision-53")
@pytest.mark.parametrize("mode", ["auto", "legacy"])
async def test_where_the_operator_requires_the_dialog_the_value_confirms_nothing(
    mode: Literal["auto", "legacy"],
) -> None:
    served = serve(fake(one_failure(), writes=False), toolsets=["tasks"], require_dialog=True)
    async with Client(served, mode=mode) as client:
        no = await client.call_tool("acknowledge_tasks", RIGHT, raise_on_error=False)
    state, seen = one_failure(), list[str]()
    served = serve(fake(state), toolsets=["tasks"], require_dialog=True)
    async with Client(
        served, mode=mode, elicitation_handler=answering("accept", YES, seen=seen)
    ) as client:
        _ = await client.call_tool("acknowledge_tasks", RIGHT)

    assert no.is_error
    assert "the operator requires the user's answer" in str(no.content)
    assert len(seen) == 1
    assert state.tasks[0].acknowledged


# --- the system report (PLMCP-89.3)


@pytest.mark.decision("decision-95")
async def test_the_system_report_shows_everything_to_who_may_see_it() -> None:
    report = await call(fake(writes=False), "get_system_report")
    restricted = await call(fake(user="e2e-reader"), "get_system_report")

    statistics = cast("Json", report["statistics"])
    status = cast("Json", report["status"])
    assert statistics["documents"] == 2
    assert statistics["file_types"] == [{"mime_type": "application/pdf", "documents": 2}]
    assert cast("Json", status["database"])["type"] == "sqlite"
    assert cast("Json", status["tasks"])["days"] == 30
    assert restricted["status"] is None
    assert cast("Json", restricted["statistics"])["documents"] == 1


@pytest.mark.decision("decision-105")
async def test_the_system_report_checks_for_an_update_on_request() -> None:
    plain = await call(fake(writes=False), "get_system_report")
    state = seeded()
    off = await call(fake(state, writes=False), "get_system_report", check_for_update=True)
    state.update_check = True
    checked = await call(fake(state, writes=False), "get_system_report", check_for_update=True)
    async with Client(serve(fake(writes=False), toolsets=["tasks"])) as client:
        [tool] = [t for t in await client.list_tools() if t.name == "get_system_report"]

    assert plain["update"] is None
    assert checked["update"] == {
        "newest_release": "v3.5.1",
        "update_available": False,
        "note": None,
    }
    assert off["update"] == {
        "newest_release": None,
        "update_available": None,
        "note": SWITCHED_OFF,
    }
    assert tool.annotations is not None
    assert (tool.annotations.open_world_hint, tool.annotations.read_only_hint) == (True, True)
    assert "GitHub" in str(tool.input_schema)
