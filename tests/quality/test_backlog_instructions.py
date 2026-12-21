"""Tests of the Backlog.md freshness helpers: refresh and drift check (PLMCP-50, PLMCP-138)."""

import io
import sys
from pathlib import Path
from typing import TYPE_CHECKING

import backlog_instructions
import pytest
import scheduled_jobs

if TYPE_CHECKING:
    from collections.abc import Sequence

START = "<!-- BACKLOG.MD GUIDELINES START -->"
END = "<!-- BACKLOG.MD GUIDELINES END -->"
TARGET = backlog_instructions.Shipped(instructions="2.0.0", data="2.0.2")


def document(version: str, *, before: str = "intro\n", after: str = "\n## Mine\nkeep\n") -> str:
    header = f"<!-- backlog.md-instructions-version: {version} -->"
    return f"{before}{START}\n{header}\nbody for {version}\n{END}\n{after}"


def config(data: str | None = "v2.0.2", name: str = "paperless-mcp") -> str:
    text = f'project_name: "{name}"\ndefault_status: "To Do"\n'
    return text + (f'backlog_data_version: "{data}"\n' if data else "")


class FakeCli:
    """Stands in for the installed CLI: `init` writes what the release ships, or refreshes."""

    def __init__(
        self,
        version: str = "2.0.0",
        data: str = "v2.0.2",
        *,
        damage: bool = False,
        stale: bool = False,
    ) -> None:
        self.version: str = version
        self.data: str = data
        self.damage: bool = damage
        self.stale: bool = stale
        self.calls: list[tuple[list[str], Path]] = []

    def __call__(self, command: Sequence[str], cwd: Path) -> str:
        self.calls.append((list(command), cwd))
        if list(command) == list(backlog_instructions.UPGRADE):
            path = cwd / backlog_instructions.CONFIG
            text = path.read_text("utf-8")
            if "backlog_data_version" not in text:
                _ = path.write_text(text + f'backlog_data_version: "{self.data}"\n', "utf-8")
            return "0\n"
        if command[2] == "scratch":
            (cwd / "backlog").mkdir()
            _ = (cwd / backlog_instructions.CONFIG).write_text(
                config(self.data, "scratch"), "utf-8"
            )
            _ = (cwd / "AGENTS.md").write_text(document(self.version, before=""), "utf-8")
            return ""
        for name in backlog_instructions.KNOWN:
            path = cwd / name
            if not path.exists():
                continue
            text = path.read_text("utf-8")
            if not self.stale:
                text = text.replace(
                    text.split("\n")[2], f"<!-- backlog.md-instructions-version: {self.version} -->"
                )
            if self.damage:
                text = text.replace("keep", "lost")
            _ = path.write_text(text, encoding="utf-8")
        return ""


def write_files(root: Path, version: str, data: str | None = "v2.0.2") -> dict[str, str]:
    texts = {"CLAUDE.md": document(version, before="c\n"), "AGENTS.md": document(version)}
    for name, text in texts.items():
        _ = (root / name).write_text(text, encoding="utf-8")
    (root / "backlog").mkdir(exist_ok=True)
    _ = (root / backlog_instructions.CONFIG).write_text(config(data), encoding="utf-8")
    return texts


def test_the_instructions_version_is_read_from_the_header_of_the_managed_block() -> None:
    assert backlog_instructions.instructions_version(document("2.0.0")) == "2.0.0"


def test_a_file_without_a_header_is_a_clear_error() -> None:
    with pytest.raises(scheduled_jobs.JobError, match=r"no backlog\.md-instructions-version"):
        _ = backlog_instructions.instructions_version("# nothing\n")


@pytest.mark.parametrize(
    ("text", "version"),
    [
        (config("v2.0.2"), "2.0.2"),
        ("backlog_data_version: '2.1.0'\n", "2.1.0"),
        (config(None), None),
    ],
)
def test_the_data_version_is_read_from_the_config(text: str, version: str | None) -> None:
    assert backlog_instructions.data_version(text) == version


def test_the_project_name_is_read_from_the_config() -> None:
    assert backlog_instructions.project_name(config(name="paperless-mcp")) == "paperless-mcp"
    with pytest.raises(scheduled_jobs.JobError, match="no project_name"):
        _ = backlog_instructions.project_name('project_name: ""\n')


def test_outside_block_is_everything_but_the_managed_block() -> None:
    text = document("1.57.4", before="a\n", after="z\n")

    assert backlog_instructions.outside_block(text) == "a\n\nz\n"
    assert backlog_instructions.outside_block(document("9.9.9", before="a\n", after="z\n")) == (
        "a\n\nz\n"
    )


def test_a_file_without_the_block_markers_is_a_clear_error() -> None:
    with pytest.raises(scheduled_jobs.JobError, match=r"managed block"):
        _ = backlog_instructions.outside_block("no markers\n")


def test_shipped_is_read_from_a_project_the_cli_initialises(tmp_path: Path) -> None:
    cli = FakeCli("2.1.0", "v2.3.0")

    assert backlog_instructions.shipped(cli, tmp_path) == backlog_instructions.Shipped(
        instructions="2.1.0", data="2.3.0"
    )
    assert cli.calls == [(["backlog", "init", "scratch", "--defaults", "--no-git"], tmp_path)]


def test_shipped_fails_when_the_cli_writes_no_data_version(tmp_path: Path) -> None:
    def old_cli(_command: Sequence[str], cwd: Path) -> str:
        (cwd / "backlog").mkdir()
        _ = (cwd / backlog_instructions.CONFIG).write_text(config(None), "utf-8")
        return ""

    with pytest.raises(scheduled_jobs.JobError, match="no backlog_data_version"):
        _ = backlog_instructions.shipped(old_cli, tmp_path)


def test_behind_compares_the_headers_with_the_shipped_instructions_not_the_cli_release() -> None:
    files = {"CLAUDE.md": document("2.0.0"), "AGENTS.md": document("1.57.4")}

    assert backlog_instructions.behind(TARGET, files, config()) == {"AGENTS.md": "1.57.4"}


def test_behind_compares_numerically_and_ignores_files_that_are_ahead() -> None:
    files = {"A.md": document("1.9.0"), "B.md": document("1.10.0"), "C.md": document("2.0.0")}
    target = backlog_instructions.Shipped(instructions="1.10.0", data="2.0.2")

    assert backlog_instructions.behind(target, files, config()) == {"A.md": "1.9.0"}


@pytest.mark.parametrize(
    ("data", "reported"),
    [("v2.0.1", "data v2.0.1"), (None, "no data version (Backlog.md 1.x)")],
)
def test_behind_names_the_config_when_its_data_is_older(data: str | None, reported: str) -> None:
    files = {"CLAUDE.md": document("2.0.0")}

    assert backlog_instructions.behind(TARGET, files, config(data)) == {
        backlog_instructions.CONFIG: reported
    }


def test_behind_is_empty_when_everything_is_current() -> None:
    assert backlog_instructions.behind(TARGET, {"CLAUDE.md": document("2.0.0")}, config()) == {}


def test_the_report_names_the_release_what_it_ships_the_files_and_the_fix() -> None:
    report = backlog_instructions.render_report("2.0.4", TARGET, {"AGENTS.md": "1.57.4"})

    assert report.splitlines()[0] == (
        "The Backlog.md files in the repository are behind the latest release 2.0.4, "
        "which ships instructions 2.0.0 and data v2.0.2:"
    )
    assert "- `AGENTS.md`: 1.57.4" in report
    assert "just backlog-update" in report


def test_refresh_runs_init_on_a_scratch_copy_and_changes_only_the_block(tmp_path: Path) -> None:
    root, scratch = tmp_path / "repo", tmp_path / "scratch"
    root.mkdir()
    scratch.mkdir()
    before = write_files(root, "1.57.4")
    cli = FakeCli()

    backlog_instructions.refresh(root, ["CLAUDE.md", "AGENTS.md"], TARGET, cli, scratch)

    assert cli.calls == [
        (
            [
                "backlog",
                "init",
                "paperless-mcp",
                "--defaults",
                "--no-agent-instructions",
                "--no-git",
            ],
            scratch,
        )
    ]
    assert (scratch / backlog_instructions.CONFIG).read_text("utf-8") == config()
    for name, old in before.items():
        new = (root / name).read_text("utf-8")
        assert backlog_instructions.instructions_version(new) == "2.0.0"
        assert backlog_instructions.outside_block(new) == backlog_instructions.outside_block(old)


def test_refresh_writes_nothing_when_a_file_changed_outside_the_block(tmp_path: Path) -> None:
    root, scratch = tmp_path / "repo", tmp_path / "scratch"
    root.mkdir()
    scratch.mkdir()
    before = write_files(root, "1.57.4")

    with pytest.raises(scheduled_jobs.JobError, match="outside the managed block"):
        backlog_instructions.refresh(
            root, ["CLAUDE.md", "AGENTS.md"], TARGET, FakeCli(damage=True), scratch
        )

    for name, old in before.items():
        assert (root / name).read_text("utf-8") == old


def test_refresh_fails_when_the_header_does_not_reach_the_shipped_version(tmp_path: Path) -> None:
    root, scratch = tmp_path / "repo", tmp_path / "scratch"
    root.mkdir()
    scratch.mkdir()
    before = write_files(root, "1.57.4")

    with pytest.raises(scheduled_jobs.JobError, match=r"still 1\.57\.4, expected 2\.0\.0"):
        backlog_instructions.refresh(root, ["CLAUDE.md"], TARGET, FakeCli(stale=True), scratch)

    assert (root / "CLAUDE.md").read_text("utf-8") == before["CLAUDE.md"]


def test_refresh_writes_nothing_when_the_cli_removes_the_markers(tmp_path: Path) -> None:
    root, scratch = tmp_path / "repo", tmp_path / "scratch"
    root.mkdir()
    scratch.mkdir()
    before = write_files(root, "1.57.4")

    def wipe(_command: Sequence[str], cwd: Path) -> str:
        _ = (cwd / "CLAUDE.md").write_text("no markers\n", encoding="utf-8")
        return ""

    with pytest.raises(scheduled_jobs.JobError, match=r"managed block"):
        backlog_instructions.refresh(root, ["CLAUDE.md"], TARGET, wipe, scratch)

    assert (root / "CLAUDE.md").read_text("utf-8") == before["CLAUDE.md"]


def test_refresh_leaves_current_files_alone(tmp_path: Path) -> None:
    _ = write_files(tmp_path, "2.0.0")
    cli = FakeCli()

    backlog_instructions.refresh(tmp_path, ["CLAUDE.md"], TARGET, cli, tmp_path / "unused")

    assert cli.calls == []


def test_refresh_refuses_a_file_the_cli_does_not_keep(tmp_path: Path) -> None:
    with pytest.raises(scheduled_jobs.JobError, match=r"README\.md"):
        backlog_instructions.refresh(tmp_path, ["README.md"], TARGET, FakeCli(), tmp_path)


def test_refresh_copies_a_file_in_a_subfolder(tmp_path: Path) -> None:
    root, scratch = tmp_path / "repo", tmp_path / "scratch"
    (root / ".github").mkdir(parents=True)
    scratch.mkdir()
    _ = write_files(root, "1.57.4")
    name = ".github/copilot-instructions.md"
    _ = (root / name).write_text(document("1.57.4"), encoding="utf-8")

    backlog_instructions.refresh(root, [name], TARGET, FakeCli(), scratch)

    assert backlog_instructions.instructions_version((root / name).read_text("utf-8")) == "2.0.0"


def test_run_in_runs_in_the_directory_and_reports_a_failure(tmp_path: Path) -> None:
    code = "import os; print(os.getcwd())"

    assert Path(backlog_instructions.run_in([sys.executable, "-c", code], tmp_path).strip()) == (
        tmp_path.resolve()
    )
    with pytest.raises(scheduled_jobs.JobError, match="exit code 3"):
        _ = backlog_instructions.run_in([sys.executable, "-c", "raise SystemExit(3)"], tmp_path)


def run_main(
    argv: list[str], *, latest: str = "2.0.4", installed: str = "2.0.4", cli: FakeCli | None = None
) -> tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    answers = {"npm": latest, "backlog": installed}
    code = backlog_instructions.main(
        argv,
        out=out,
        err=err,
        runner=lambda command: answers[command[0]] + "\n",
        cli=cli or FakeCli(),
    )
    return code, out.getvalue(), err.getvalue()


def check_args(root: Path, *names: str) -> list[str]:
    files = [str(root / name) for name in names]
    report, cfg = str(root / "report.md"), str(root / backlog_instructions.CONFIG)
    return ["check", *files, "--report", report, "--config", cfg]


def test_main_check_writes_the_report_and_exits_10_on_drift(tmp_path: Path) -> None:
    _ = write_files(tmp_path, "1.57.4", data=None)

    code, out, _ = run_main(check_args(tmp_path, "CLAUDE.md", "AGENTS.md"))

    assert code == scheduled_jobs.DRIFT_EXIT_CODE
    assert out == (
        "drift: 2.0.4 ships instructions 2.0.0 and data v2.0.2, "
        "behind: CLAUDE.md, AGENTS.md, backlog/config.yml\n"
    )
    assert "just backlog-update" in (tmp_path / "report.md").read_text("utf-8")


def test_main_check_exits_0_and_writes_nothing_when_current(tmp_path: Path) -> None:
    _ = write_files(tmp_path, "2.0.0")

    code, out, _ = run_main(check_args(tmp_path, "CLAUDE.md"))

    assert (code, out) == (0, "no drift: 2.0.4 ships instructions 2.0.0 and data v2.0.2\n")
    assert not (tmp_path / "report.md").exists()


def test_main_check_asks_npm_and_the_installed_cli(tmp_path: Path) -> None:
    commands: list[list[str]] = []
    _ = write_files(tmp_path, "2.0.0")

    def runner(command: Sequence[str]) -> str:
        commands.append(list(command))
        return "2.0.4\n"

    code = backlog_instructions.main(
        check_args(tmp_path, "CLAUDE.md"),
        out=io.StringIO(),
        err=io.StringIO(),
        runner=runner,
        cli=FakeCli(),
    )

    assert code == 0
    assert commands == [["npm", "view", "backlog.md", "version"], ["backlog", "--version"]]


def test_main_check_refuses_an_installed_cli_that_is_not_the_latest(tmp_path: Path) -> None:
    _ = write_files(tmp_path, "2.0.0")

    code, _, err = run_main(check_args(tmp_path, "CLAUDE.md"), installed="1.57.4")

    assert code == 1
    assert "installed CLI is 1.57.4, the latest release 2.0.4" in err
    assert "just backlog-install" in err


def test_main_check_rejects_a_version_that_is_not_a_release(tmp_path: Path) -> None:
    _ = write_files(tmp_path, "2.0.0")

    code, _, err = run_main(check_args(tmp_path, "CLAUDE.md"), latest="not-a-version")

    assert code == 1
    assert "not a release version" in err


def test_main_refresh_upgrades_the_data_and_refreshes_the_blocks(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _ = write_files(tmp_path, "1.57.4", data=None)
    monkeypatch.chdir(tmp_path)
    cli = FakeCli()

    code, out, _ = run_main(["refresh", "CLAUDE.md", "AGENTS.md"], cli=cli)

    assert code == 0
    assert out == (
        "refreshed with 2.0.4 to instructions 2.0.0 and data v2.0.2: CLAUDE.md, AGENTS.md\n"
    )
    assert cli.calls[0] == (list(backlog_instructions.UPGRADE), tmp_path)
    assert (
        backlog_instructions.data_version(
            (tmp_path / backlog_instructions.CONFIG).read_text("utf-8")
        )
        == "2.0.2"
    )
    for name in ("CLAUDE.md", "AGENTS.md"):
        text = (tmp_path / name).read_text("utf-8")
        assert backlog_instructions.instructions_version(text) == "2.0.0"


def test_main_refresh_fails_when_the_data_was_not_upgraded(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _ = write_files(tmp_path, "2.0.0", data="v2.0.1")
    monkeypatch.chdir(tmp_path)

    code, _, err = run_main(["refresh", "CLAUDE.md"])

    assert code == 1
    assert "still has data v2.0.1, expected v2.0.2" in err
