"""Which tests a pull request runs (scripts/ci_scope.py, decision-122)."""

import io
from pathlib import Path
from typing import cast

import ci_scope
import pytest
import yaml

ROOT = Path(__file__).parents[2]
CI = ROOT / ".github" / "workflows" / "ci.yml"

pytestmark = pytest.mark.decision("decision-122")


@pytest.mark.parametrize(
    "path",
    [
        "backlog/tasks/plmcp-1 - A-task.md",
        "backlog/decisions/decision-1 - A-decision.md",
        "docs/development.md",
        "docs/tools.md",
        "docs/demo/Dockerfile",
        "README.md",
        "AGENTS.md",
        "Dockerfile",
        ".dockerignore",
        ".trivyignore",
        "tests/e2e/compose.yaml",
        "tests/e2e/compose.imap.yaml",
        ".github/dependabot.yml",
        ".github/workflows/image.yml",
        "server.json",
        "plugin/.mcp.json",
        "assets/logo.svg",
    ],
)
def test_a_file_that_no_unit_test_runs_is_no_code(path: str) -> None:
    assert not ci_scope.is_code(path)


@pytest.mark.parametrize(
    "path",
    [
        "src/mcp_server_paperless/server.py",
        "tests/tools/test_registry.py",
        "tests/e2e/helpers.py",
        "tests/rendering/__snapshots__/test_runner.ambr",
        "scripts/e2e_ci.py",
        "pyproject.toml",
        "uv.lock",
        "justfile",
        "typings/pypdfium2/__init__.pyi",
        "docs/vendor/paperless/openapi.json",
        ".github/workflows/ci.yml",
        ".github/tools/requirements.txt",
        ".pre-commit-config.yaml",
        ".python-version",
        "a-new-top-level-file",
    ],
)
def test_everything_else_is_code(path: str) -> None:
    assert ci_scope.is_code(path)


@pytest.mark.parametrize(
    ("changed", "scope"),
    [
        ("backlog/tasks/a.md\nDockerfile\n", "files"),
        ("backlog/tasks/a.md\nsrc/mcp_server_paperless/server.py\n", "all"),
        ("", "files"),
    ],
)
def test_one_file_of_code_runs_every_test(changed: str, scope: str) -> None:
    out = io.StringIO()

    assert ci_scope.main(io.StringIO(changed), out) == 0
    assert out.getvalue() == f"{scope}\n"


def test_ci_runs_every_test_unless_a_pull_request_changes_no_code() -> None:
    flow = cast("dict[str, dict[str, dict[str, object]]]", yaml.safe_load(CI.read_text("utf-8")))
    jobs = flow["jobs"]
    shards = {step.get("name", step.get("run")): step for step in steps_of(jobs["tests"])}
    checks = {step.get("name", step.get("run")): step for step in steps_of(jobs["check"])}

    for steps in (shards, checks):
        scope = steps["Scope of the tests"]
        assert "github.event_name == 'pull_request'" in scope["if"]
        assert "scripts/ci_scope.py" in scope["run"]
    assert shards["Run the shard"]["if"] == "steps.scope.outputs.scope != 'files'"
    combine = "just cov-combine origin/main 2 shards/*/.coverage"
    assert checks[combine]["if"] == "steps.scope.outputs.scope != 'files'"
    assert checks["just test-files"]["if"] == "steps.scope.outputs.scope == 'files'"
    # The gates that read every file run on every pull request.
    for gate in ("lock-check", "lint", "format-check", "typecheck", "imports", "deps", "secrets"):
        assert "if" not in checks[f"just {gate}"], gate


def steps_of(job: dict[str, object]) -> list[dict[str, str]]:
    return cast("list[dict[str, str]]", job["steps"])
