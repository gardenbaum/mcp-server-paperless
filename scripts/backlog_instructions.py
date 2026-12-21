"""Keep the Backlog.md CLI and the files it writes current (PLMCP-50, PLMCP-138).

Since Backlog.md 2.0 two things in the repository belong to the CLI release: the managed block of
CLAUDE.md and AGENTS.md, whose header names the *instructions* version (2.0.4 ships 2.0.0, so it
is not the CLI version), and ``backlog_data_version`` in ``backlog/config.yml``, which the CLI
raises on its first command in the repository. What the latest release ships is read from a
throwaway project the installed CLI initialises.

Subcommands (see the justfile recipes `backlog-update` and `backlog-drift-check`):

* ``refresh``: let the installed CLI upgrade ``backlog/`` and rewrite the managed block of the
  given files. ``backlog init`` refreshes outdated blocks; it runs on a scratch copy of the files
  and of ``config.yml``, and a file is written back only when its text outside the block is
  unchanged and its header reached the shipped version.
* ``check``: compare the headers and the data version with what the latest release ships (the
  installed CLI must be that release) and write a report when one is behind (exit code
  ``DRIFT_EXIT_CODE``).
"""

import argparse
import re
import subprocess
import sys
import tempfile
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import TextIO

from scheduled_jobs import DRIFT_EXIT_CODE, JobError, Runner, parse_version, run

# The files whose existing managed block `backlog init` refreshes.
KNOWN = ("CLAUDE.md", "AGENTS.md", "GEMINI.md", ".github/copilot-instructions.md")
CONFIG = "backlog/config.yml"
# Any read command: on a project with older data the CLI upgrades it first.
UPGRADE = ("backlog", "task", "list", "--plain", "--count")
# Runs a command in a directory and returns its standard output.
Cli = Callable[[Sequence[str], Path], str]

_START = "<!-- BACKLOG.MD GUIDELINES START -->"
_END = "<!-- BACKLOG.MD GUIDELINES END -->"
_HEADER = re.compile(r"<!-- backlog\.md-instructions-version: (\S+) -->")
_DATA = re.compile(r"""^backlog_data_version:\s*["']?v?([^"'\s]+)["']?\s*$""", re.MULTILINE)
_NAME = re.compile(r"""^project_name:\s*["']?(.*?)["']?\s*$""", re.MULTILINE)


@dataclass(frozen=True)
class Shipped:
    """What a CLI release writes: the instructions header and the data version."""

    instructions: str
    data: str


def instructions_version(text: str) -> str:
    """The instructions version named by the header of the managed block."""
    match = _HEADER.search(text)
    if not match:
        message = "no backlog.md-instructions-version header in the file"
        raise JobError(message)
    return match[1]


def data_version(config: str) -> str | None:
    """The ``backlog_data_version`` of a config.yml, without its ``v``; None before 2.0."""
    match = _DATA.search(config)
    return match[1] if match else None


def project_name(config: str) -> str:
    """The ``project_name`` of a config.yml."""
    match = _NAME.search(config)
    if not match or not match[1]:
        message = f"no project_name in {CONFIG}"
        raise JobError(message)
    return match[1]


def outside_block(text: str) -> str:
    """Everything except the managed block (its marker lines and the lines between them)."""
    start, end = text.find(_START), text.find(_END)
    if start < 0 or end < start:
        message = "no managed block (BACKLOG.MD GUIDELINES START/END) in the file"
        raise JobError(message)
    return text[:start] + text[end + len(_END) :]


def run_in(command: Sequence[str], cwd: Path) -> str:
    """Run a command in ``cwd`` and return its standard output; a failure becomes a JobError."""
    finished = subprocess.run(  # noqa: S603 -- fixed argument vectors built by this module
        command, cwd=cwd, capture_output=True, text=True, check=False
    )
    if finished.returncode:
        message = f"{command[0]} failed with exit code {finished.returncode}: {finished.stderr}"
        raise JobError(message)
    return finished.stdout


def shipped(cli: Cli, scratch: Path) -> Shipped:
    """What the installed CLI writes, read from a new project it initialises in ``scratch``."""
    _ = cli(["backlog", "init", "scratch", "--defaults", "--no-git"], scratch)
    data = data_version((scratch / CONFIG).read_text("utf-8"))
    if data is None:
        message = f"the CLI wrote no backlog_data_version to {CONFIG}"
        raise JobError(message)
    _ = parse_version(data)
    instructions = instructions_version((scratch / "AGENTS.md").read_text("utf-8"))
    _ = parse_version(instructions)
    return Shipped(instructions=instructions, data=data)


def behind(target: Shipped, files: Mapping[str, str], config: str) -> dict[str, str]:
    """The files older than ``target``, with their version (``config.yml``: its data version)."""
    older: dict[str, str] = {}
    for name, text in files.items():
        version = instructions_version(text)
        if parse_version(version) < parse_version(target.instructions):
            older[name] = version
    data = data_version(config)
    if data is None or parse_version(data) < parse_version(target.data):
        older[CONFIG] = f"data v{data}" if data else "no data version (Backlog.md 1.x)"
    return older


def render_report(release: str, target: Shipped, older: Mapping[str, str]) -> str:
    """The issue body: the release, what it ships, the files behind it and the fix."""
    lines = [
        (
            f"The Backlog.md files in the repository are behind the latest release {release}, "
            f"which ships instructions {target.instructions} and data v{target.data}:"
        ),
        "",
        *(f"- `{name}`: {version}" for name, version in older.items()),
        "",
        (
            "Run `just backlog-update` (installs the latest CLI, lets it upgrade `backlog/` and "
            "refreshes the managed block of CLAUDE.md and AGENTS.md), review the diff and "
            "commit it."
        ),
    ]
    return "\n".join(lines) + "\n"


def _check_refreshed(name: str, before: str, after: str, expected: str) -> None:
    if outside_block(after) != outside_block(before):
        message = f"{name} changed outside the managed block"
        raise JobError(message)
    version = instructions_version(after)
    if version != expected:
        message = f"{name} is still {version}, expected {expected}: the CLI did not refresh it"
        raise JobError(message)


def refresh(root: Path, names: Sequence[str], target: Shipped, cli: Cli, scratch: Path) -> None:
    """Refresh the managed block of each file on a copy in ``scratch``; only the block may change.

    Nothing in ``root`` is written unless every file passed its checks.
    """
    for name in names:
        if name not in KNOWN:
            message = f"{name} is not a file the CLI keeps instructions in ({', '.join(KNOWN)})"
            raise JobError(message)
    before = {name: (root / name).read_text("utf-8") for name in names}
    stale = [
        name for name, text in before.items() if instructions_version(text) != target.instructions
    ]
    if not stale:
        return
    config = (root / CONFIG).read_text("utf-8")
    (scratch / CONFIG).parent.mkdir(parents=True, exist_ok=True)
    _ = (scratch / CONFIG).write_text(config, encoding="utf-8")
    for name in stale:
        (scratch / name).parent.mkdir(parents=True, exist_ok=True)
        _ = (scratch / name).write_text(before[name], encoding="utf-8")
    command = ["backlog", "init", project_name(config), "--defaults", "--no-agent-instructions"]
    _ = cli([*command, "--no-git"], scratch)
    after = {name: (scratch / name).read_text("utf-8") for name in stale}
    for name in stale:
        _check_refreshed(name, before[name], after[name], target.instructions)
    for name in stale:
        _ = (root / name).write_text(after[name], encoding="utf-8")


class _Args(argparse.Namespace):
    command: str = ""
    files: list[Path] = []  # noqa: RUF012 -- argparse assigns it
    report: Path = Path()
    config: Path = Path(CONFIG)


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    refreshing = commands.add_parser("refresh", help="upgrade backlog/ and refresh the blocks")
    _ = refreshing.add_argument("files", nargs="+", type=Path, help="files the CLI keeps")
    check = commands.add_parser("check", help="compare the latest release with the repository")
    _ = check.add_argument("files", nargs="+", type=Path)
    _ = check.add_argument("--report", type=Path, required=True, help="written only on drift")
    _ = check.add_argument("--config", type=Path, default=Path(CONFIG))
    return parser


def _first_line(text: str) -> str:
    lines = text.strip().splitlines()
    return lines[0].strip() if lines else ""


def _installed(runner: Runner) -> str:
    version = _first_line(runner(["backlog", "--version"]))
    _ = parse_version(version)
    return version


def _refresh(args: _Args, out: TextIO, runner: Runner, cli: Cli) -> int:
    installed = _installed(runner)
    root = Path.cwd()
    _ = cli(UPGRADE, root)
    with tempfile.TemporaryDirectory() as probe, tempfile.TemporaryDirectory() as scratch:
        target = shipped(cli, Path(probe))
        names = [path.as_posix() for path in args.files]
        refresh(root, names, target, cli, Path(scratch))
    data = data_version((root / CONFIG).read_text("utf-8"))
    if data is None or parse_version(data) < parse_version(target.data):
        message = f"{CONFIG} still has data v{data}, expected v{target.data}"
        raise JobError(message)
    shipped_text = f"instructions {target.instructions} and data v{target.data}"
    _ = out.write(f"refreshed with {installed} to {shipped_text}: {', '.join(names)}\n")
    return 0


def _check(args: _Args, out: TextIO, runner: Runner, cli: Cli) -> int:
    latest = _first_line(runner(["npm", "view", "backlog.md", "version"]))
    _ = parse_version(latest)
    installed = _installed(runner)
    if installed != latest:
        message = (
            f"the installed CLI is {installed}, the latest release {latest}: "
            "run `just backlog-install` first"
        )
        raise JobError(message)
    with tempfile.TemporaryDirectory() as probe:
        target = shipped(cli, Path(probe))
    files = {path.name: path.read_text("utf-8") for path in args.files}
    older = behind(target, files, args.config.read_text("utf-8"))
    summary = f"{latest} ships instructions {target.instructions} and data v{target.data}"
    if not older:
        _ = out.write(f"no drift: {summary}\n")
        return 0
    _ = args.report.write_text(render_report(latest, target, older), encoding="utf-8")
    _ = out.write(f"drift: {summary}, behind: {', '.join(older)}\n")
    return DRIFT_EXIT_CODE


def main(
    argv: Sequence[str],
    *,
    out: TextIO,
    err: TextIO,
    runner: Runner = run,
    cli: Cli = run_in,
) -> int:
    """Run one subcommand; returns the process exit code (``DRIFT_EXIT_CODE`` on drift)."""
    args = _parser().parse_args(argv, namespace=_Args())
    try:
        if args.command == "refresh":
            return _refresh(args, out, runner, cli)
        return _check(args, out, runner, cli)
    except (JobError, OSError) as error:
        _ = err.write(f"backlog_instructions: {error}\n")
        return 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:], out=sys.stdout, err=sys.stderr))
