"""Fixtures shared by every test level."""

import logging
import sys
import threading
import warnings
from typing import TYPE_CHECKING, cast

import ci_scope
import e2e_ci
import pytest
from e2e.helpers import BASE_URL, Stack, client, seed, token_for, wait_ready
from fakes.accounts import BLIND, READER

from mcp_server_paperless.observability import QUIET_LOGGERS

if TYPE_CHECKING:
    from collections.abc import Iterator

    from _pytest.config import Config
    from _pytest.config.argparsing import Parser


def pytest_addoption(parser: Parser) -> None:
    """`--e2e-shard K/N` runs one shard of the live suite; `--write-docs` writes docs/tools.md."""
    parser.addoption(
        "--e2e-shard",
        default=None,
        type=e2e_ci.parse_shard,
        metavar="K/N",
        help="keep only the test modules of shard K out of N (balanced by measured duration)",
    )
    parser.addoption(
        "--unit-shard",
        default=None,
        type=e2e_ci.parse_shard,
        metavar="K/N",
        help="keep only the tests of shard K out of N (CI's test jobs, scripts/ci_scope.py split)",
    )
    parser.addoption(
        "--write-docs",
        action="store_true",
        default=False,
        help="write docs/tools.md from the tool surface, not only compare (just docs-tools)",
    )


@pytest.hookimpl(trylast=True)
def pytest_collection_modifyitems(config: Config, items: list[pytest.Item]) -> None:
    """Deselect the modules of the other shards, after `-m` has chosen the tests of the run.

    A whole module goes to one shard (its fixtures and the stack's state stay together), and the
    assignment depends only on the module paths, so the shards partition the suite exactly.
    """
    unit = cast("tuple[int, int] | None", config.getoption("--unit-shard"))
    if unit is not None:
        keep_unit_shard(config, items, *unit)
    shard = cast("tuple[int, int] | None", config.getoption("--e2e-shard"))
    if shard is None:
        return
    index, count = shard
    module_of = {item: item.path.relative_to(config.rootpath).as_posix() for item in items}
    plan = e2e_ci.assign_shards(sorted(set(module_of.values())), count=count)
    kept = [item for item in items if plan[module_of[item]] == index]
    dropped = [item for item in items if plan[module_of[item]] != index]
    config.hook.pytest_deselected(items=dropped)
    items[:] = kept


def keep_unit_shard(config: Config, items: list[pytest.Item], index: int, count: int) -> None:
    """Deselect the tests of the other unit shards; a test's group keeps to one shard."""

    def group(item: pytest.Item) -> str | None:
        marker = item.get_closest_marker("xdist_group")
        if marker is not None:
            return str(cast("object", marker.args[0]))
        # Syrupy counts a snapshot as unused when its test runs in the other shard: a module with a
        # snapshot file keeps to one shard.
        snapshots = item.path.parent / "__snapshots__" / f"{item.path.stem}.ambr"
        return item.path.as_posix() if snapshots.is_file() else None

    shards = ci_scope.split([(item.nodeid, group(item)) for item in items], count=count)
    kept = [item for item, shard in zip(items, shards, strict=True) if shard == index]
    dropped = [item for item, shard in zip(items, shards, strict=True) if shard != index]
    config.hook.pytest_deselected(items=dropped)
    items[:] = kept


@pytest.fixture
def anyio_backend() -> str:
    """Async tests (`pytest.mark.anyio`) run on asyncio, the event loop FastMCP uses."""
    return "asyncio"


@pytest.fixture
def isolated_logging() -> Iterator[None]:
    """Undo what `configure_logging` changes in the process-wide logging setup."""
    root = logging.getLogger()
    quiet = [logging.getLogger(name) for name in QUIET_LOGGERS]
    handlers, level, levels = root.handlers[:], root.level, [q.level for q in quiet]
    factory = logging.getLogRecordFactory()
    hooks = sys.excepthook, threading.excepthook, sys.unraisablehook, warnings.showwarning
    yield
    logging.setLogRecordFactory(factory)
    sys.excepthook, threading.excepthook, sys.unraisablehook, warnings.showwarning = hooks
    for handler in root.handlers[:]:
        root.removeHandler(handler)
    for handler in handlers:
        root.addHandler(handler)
    root.setLevel(level)
    for logger, saved in zip(quiet, levels, strict=True):
        logger.setLevel(saved)


@pytest.fixture(scope="session")
def stack() -> Iterator[Stack]:
    """The ready, seeded Paperless stack (E2E tests and the live contract backend)."""
    admin_token = wait_ready()
    with client(admin_token) as admin:
        seeded = seed(admin)
        reader_token = token_for(*READER)
        blind_token = token_for(*BLIND)
        with client(reader_token) as reader:
            yield Stack(
                base_url=BASE_URL,
                admin=admin,
                reader=reader,
                seeded=seeded,
                admin_token=admin_token,
                reader_token=reader_token,
                blind_token=blind_token,
            )
