"""A wrong toolset selection over stdio and over HTTP, on both protocol eras (decision-97).

The real entrypoints run in processes. The settings are checked, and the toolsets selected, before
the stdio server reads its first message and before the HTTP server opens its port, so the protocol
era cannot change what happens: no client of either era gets an answer. Both eras are still
covered. Over stdio the first messages of a client of each era are written to the process, which
answers none of them; over HTTP the first request of each era finds nothing listening. Either way
the process ends with exit code 1 and one line on stderr that says what to write.

The processes run side by side, once for the module, so that the module stays fast.
"""

import json
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final, Literal

import httpx2
import pytest
from harness import TOKEN, refused_url
from test_confirmation_http import ANNA, HANDSHAKE, META, SESSIONLESS, Handshake

if TYPE_CHECKING:
    from collections.abc import Mapping

    from confirmation import Json

# One xdist worker runs the whole module: its module fixture starts every process at once.
pytestmark = [
    pytest.mark.decision("decision-97"),
    pytest.mark.decision("decision-4"),
    pytest.mark.xdist_group("wrong_selection"),
]

type Transport = Literal["stdio", "http"]
type Era = Literal["handshake", "sessionless"]
ERAS: Final[tuple[Era, ...]] = ("handshake", "sessionless")
PREFIX: Final = "mcp-server-paperless: "
KNOWN: Final = (
    " Known toolsets: admin, ai, bulk, core, mail, ocr, pdf, permissions, raw, sharing, tasks,"
    " trash, versions, views, workflows, or all; name:read offers only the tools of a toolset that"
    " change nothing."
)
# PAPERLESS_MCP_TOOLSETS, other settings, and the whole line the process ends with.
CASES: Final[dict[str, tuple[str, Mapping[str, str], str]]] = {
    "unknown name": (
        "core,pdff",
        {},
        f"Unknown toolset in PAPERLESS_MCP_TOOLSETS: pdff. Did you mean pdf:read?{KNOWN}",
    ),
    "unknown suffix": (
        "core,mail:write",
        {},
        f"Unknown toolset in PAPERLESS_MCP_TOOLSETS: mail:write. Did you mean mail:read?{KNOWN}",
    ),
    "unknown name and suffix": (
        "documents:write",
        {},
        f"Unknown toolset in PAPERLESS_MCP_TOOLSETS: documents:write.{KNOWN}",
    ),
    "all read": (
        "all:read",
        {},
        (
            "all:read is not a selection of PAPERLESS_MCP_TOOLSETS. To offer every toolset only "
            "for reading, set PAPERLESS_MCP_TOOLSETS=all and PAPERLESS_MCP_READ_ONLY=true."
        ),
    ),
    "with and without the suffix": (
        "mail,mail:read",
        {},
        "PAPERLESS_MCP_TOOLSETS names a toolset both with and without :read: mail. Write it once.",
    ),
    "all beside a name": (
        "all,mail:read",
        {},
        (
            "invalid configuration: PAPERLESS_MCP_TOOLSETS: Value error, all stands alone; do not "
            "combine it with toolset names. To offer some toolsets only for reading, list every "
            "toolset (core,ai,mail:read)"
        ),
    ),
    "empty": (
        " , ",
        {},
        (
            "invalid configuration: PAPERLESS_MCP_TOOLSETS: Value error, name at least one "
            "toolset, or all"
        ),
    ),
    # pdf's only reading tool is disabled: its reading part is empty.
    "a reading part that is empty": (
        "pdf:read",
        {"PAPERLESS_MCP_DISABLED_TOOLS": "inspect_pdf"},
        (
            "No tools are left to offer: PAPERLESS_MCP_TOOLSETS, PAPERLESS_MCP_READ_ONLY, "
            "PAPERLESS_MCP_DISABLED_TOOLS and the capabilities of this Paperless leave no tool."
        ),
    ),
}
STDIO: Final = ["-m", "mcp_server_paperless"]
HTTP: Final = ["-c", "from mcp_server_paperless.cli import main_http; main_http()"]
# A process that serves despite the selection is ended after this many seconds.
TIMEOUT: Final = 30


def initialize() -> Json:
    """The first message of a client up to 2025-11-25."""
    params = {
        "protocolVersion": HANDSHAKE,
        "capabilities": {},
        "clientInfo": {"name": "t", "version": "1"},
    }
    return {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": params}


def listing() -> Json:
    """The first message of a 2026-07-28 client, which needs no handshake."""
    meta = {
        f"{META}protocolVersion": SESSIONLESS,
        f"{META}clientInfo": {"name": "t", "version": "1"},
        f"{META}clientCapabilities": {},
    }
    return {"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {"_meta": meta}}


def first_messages(era: Era) -> list[Json]:
    """What a client of `era` writes before it waits for an answer, and what follows at once."""
    if era == "handshake":
        initialized: Json = {"jsonrpc": "2.0", "method": "notifications/initialized"}
        return [initialize(), initialized, {"jsonrpc": "2.0", "id": 2, "method": "tools/list"}]
    return [listing()]


def headers(era: Era) -> dict[str, str]:
    if era == "handshake":
        return Handshake.headers(ANNA)
    return {**Handshake.headers(ANNA, version=SESSIONLESS), "Mcp-Method": "tools/list"}


@dataclass(frozen=True)
class Ended:
    """How a process ended: its exit code (None: it was still serving), stdout and stderr."""

    code: int | None
    stdout: str
    stderr: str


@dataclass(frozen=True)
class Run:
    """One process to start."""

    transport: Transport
    case: str
    era: Era | None
    port: int | None


def environment(case: str, port: int | None) -> dict[str, str]:
    toolsets, more, _ = CASES[case]
    given = {k: v for k, v in os.environ.items() if not k.upper().startswith("PAPERLESS_")}
    given |= {"PAPERLESS_URL": refused_url(), "PAPERLESS_TOKEN": TOKEN}
    given |= {"PAPERLESS_MCP_STARTUP_TIMEOUT": "2", "PAPERLESS_MCP_TOOLSETS": toolsets, **more}
    if port is not None:
        given |= {"PAPERLESS_MCP_HTTP_PORT": str(port), "PAPERLESS_MCP_HTTP_AUTH_TOKENS": ANNA}
    return given


def end(run: Run) -> Ended:
    arguments = STDIO if run.transport == "stdio" else HTTP
    process = subprocess.Popen(  # noqa: S603 -- this interpreter and this package's entrypoints
        [sys.executable, *arguments],
        env=environment(run.case, run.port),
        stdin=subprocess.PIPE if run.era else subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    lines = "".join(json.dumps(m) + "\n" for m in first_messages(run.era)) if run.era else None
    try:
        stdout, stderr = process.communicate(lines, timeout=TIMEOUT)
    except subprocess.TimeoutExpired:
        process.kill()
        stdout, stderr = process.communicate()
        return Ended(None, stdout, stderr)
    return Ended(process.returncode, stdout, stderr)


def free_port() -> int:
    port = httpx2.URL(refused_url()).port
    assert port is not None
    return port


@pytest.fixture(scope="module")
def ended() -> dict[Run, Ended]:
    """Every process of the module, run side by side; the HTTP ones get no message."""
    runs = [Run("stdio", case, era, None) for case in CASES for era in ERAS]
    runs += [Run("http", case, None, free_port()) for case in CASES]
    with ThreadPoolExecutor(max_workers=max(2, os.cpu_count() or 1)) as pool:
        return dict(zip(runs, pool.map(end, runs), strict=True))


def by(ended: Mapping[Run, Ended], transport: Transport, case: str, era: Era | None) -> Ended:
    [found] = [
        e
        for r, e in ended.items()
        if (r.transport, r.case, r.era) == (transport, case, era if transport == "stdio" else None)
    ]
    return found


def port_of(ended: Mapping[Run, Ended], case: str) -> int:
    [port] = [r.port for r in ended if r.transport == "http" and r.case == case]
    assert port is not None
    return port


@pytest.mark.parametrize("era", ERAS)
@pytest.mark.parametrize("case", CASES)
def test_a_wrong_selection_answers_no_stdio_client_and_says_what_to_write(
    ended: dict[Run, Ended], case: str, era: Era
) -> None:
    done = by(ended, "stdio", case, era)

    assert done.code == 1, done.stderr
    assert done.stdout == ""  # not even the answer to the first message
    assert done.stderr == f"{PREFIX}{CASES[case][2]}\n"


@pytest.mark.parametrize("era", ERAS)
@pytest.mark.parametrize("case", CASES)
def test_a_wrong_selection_serves_no_http_client_and_says_what_to_write(
    ended: dict[Run, Ended], case: str, era: Era
) -> None:
    done = by(ended, "http", case, None)
    url = f"http://127.0.0.1:{port_of(ended, case)}/mcp"

    with pytest.raises(httpx2.ConnectError):
        _ = httpx2.post(url, json=first_messages(era)[0], headers=headers(era), timeout=5)
    assert done.code == 1, done.stderr
    assert done.stdout == ""
    assert done.stderr == f"{PREFIX}{CASES[case][2]}\n"
