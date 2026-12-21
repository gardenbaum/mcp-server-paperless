"""Guards for the dependency updates (decision-118, decision-120): Dependabot covers what is pinned.

The configuration is read as text and YAML; nothing here asks GitHub. Whether Dependabot opens its
pull requests is seen on GitHub.
"""

import os
import re
from pathlib import Path
from typing import cast

import pytest
import yaml

ROOT = Path(__file__).parents[2]
CONFIG = ROOT / ".github" / "dependabot.yml"
WORKFLOWS = ROOT / ".github" / "workflows"
TOOLS = ROOT / ".github" / "tools" / "requirements.txt"
INSTALL = "uv tool install rust-just --constraints .github/tools/requirements.txt"
# History, not configuration: finished tasks, superseded decisions and third-party documentation.
# Folders no maintained file lives in; of the hidden ones only these hold any.
SKIPPED = {"mutants", "node_modules", "__pycache__", "dist", "htmlcov"}
HIDDEN = {".github", ".claude-plugin", ".cursor-plugin"}
HISTORY = (
    "backlog/archive/",
    "backlog/completed/",
    "backlog/decisions/",
    "backlog/tasks/",
    "docs/vendor/",
)
DIGEST = re.compile(r"^\s*(?:FROM|image:)\s+\S+@sha256:[0-9a-f]{64}", re.MULTILINE)
VERSION_UPDATES = ["version-update:semver-major", "version-update:semver-minor"]
MAJOR = ["version-update:semver-major"]
# The services the compose files of the reference release ship; they move with that release.
REFERENCE_SERVICES = ("gotenberg/gotenberg", "apache/tika", "postgres")

pytestmark = [pytest.mark.decision("decision-118"), pytest.mark.decision("decision-120")]


def mapping(value: object) -> dict[str, object]:
    """The value as a string-keyed mapping; fails the test when it is not one."""
    assert isinstance(value, dict)
    return {str(key): item for key, item in cast("dict[object, object]", value).items()}


def entries() -> list[dict[str, object]]:
    config = mapping(cast("object", yaml.safe_load(CONFIG.read_text(encoding="utf-8"))))
    assert config["version"] == 2
    return [mapping(item) for item in cast("list[object]", config["updates"])]


def covered() -> set[tuple[str, str]]:
    """Every (ecosystem, directory) pair Dependabot updates."""
    found = [(str(entry["package-ecosystem"]), str(entry["directory"])) for entry in entries()]
    assert len(found) == len(set(found)), "Dependabot refuses two entries for one pair"
    return set(found)


def tracked() -> list[str]:
    """The files of the checkout, without tool output and the ones that record history."""
    found: list[str] = []
    for folder, folders, files in os.walk(ROOT):
        relative = Path(folder).relative_to(ROOT)
        folders[:] = [
            name
            for name in folders
            if name not in SKIPPED and (not name.startswith(".") or name in HIDDEN)
        ]
        found += [(relative / name).as_posix() for name in files]
    return [path for path in found if not path.startswith(HISTORY)]


def ignored(ecosystem: str, directory: str) -> dict[str, object]:
    """Dependency name to the update types an entry ignores (None: every update)."""
    found = [
        entry
        for entry in entries()
        if (entry["package-ecosystem"], entry["directory"]) == (ecosystem, directory)
    ]
    assert len(found) == 1
    rules = [mapping(item) for item in cast("list[object]", found[0].get("ignore", []))]
    return {str(rule["dependency-name"]): rule.get("update-types") for rule in rules}


def test_dependabot_covers_every_ecosystem_the_repository_pins() -> None:
    assert covered() == {
        ("uv", "/"),
        ("github-actions", "/"),
        ("docker", "/"),
        ("docker", "/docs/demo"),
        ("docker-compose", "/tests/e2e"),
        ("pre-commit", "/"),
        ("pip", "/.github/tools"),
    }


def test_every_file_with_a_digest_pinned_image_has_an_entry_for_its_directory() -> None:
    pinned = [
        path
        for path in tracked()
        if re.search(r"(?:^|/)(?:Dockerfile|compose[\w.-]*\.ya?ml)$", path)
        and DIGEST.search((ROOT / path).read_text(encoding="utf-8"))
    ]
    assert "Dockerfile" in pinned
    assert "tests/e2e/compose.yaml" in pinned
    for path in pinned:
        name = Path(path).name
        ecosystem = "docker" if name == "Dockerfile" else "docker-compose"
        directory = "/" + Path(path).parent.as_posix().removeprefix(".")
        assert (ecosystem, directory) in covered(), path


def test_every_entry_runs_weekly_and_waits_for_a_release_to_settle() -> None:
    for entry in entries():
        schedule = mapping(entry["schedule"])
        assert schedule == {
            "interval": "weekly",
            "day": "monday",
            "time": "05:00",
            "timezone": "Europe/Zurich",
        }
        assert mapping(entry["cooldown"]) == {"default-days": 3}
        assert "multi-ecosystem-group" not in entry


def test_nothing_switches_an_entry_off() -> None:
    for entry in entries():
        assert entry.get("open-pull-requests-limit") != 0
        assert "allow" not in entry
        assert "exclude-paths" not in entry


def test_only_the_python_the_paperless_and_the_reference_images_are_held_back() -> None:
    """Python follows its digest only; Paperless moves with the reference release.

    The services its compose files ship (Gotenberg, Tika, PostgreSQL) and the demo recorder
    take minor and patch updates only: a major is a step of its own (decision-120).
    """
    assert ignored("docker", "/") == {"python": VERSION_UPDATES}
    # Dependabot names an image without its registry (ghcr.io).
    assert ignored("docker-compose", "/tests/e2e") == {
        "paperless-ngx/paperless-ngx": None,
        **dict.fromkeys(REFERENCE_SERVICES, MAJOR),
    }
    assert ignored("docker", "/docs/demo") == {"charmbracelet/vhs": MAJOR}
    held = {("docker", "/"), ("docker-compose", "/tests/e2e"), ("docker", "/docs/demo")}
    for ecosystem, directory in covered() - held:
        assert ignored(ecosystem, directory) == {}


def test_renovate_is_gone_from_the_maintained_files() -> None:
    files = tracked()

    assert not [path for path in files if "renovate" in path.lower()]
    mentions = [
        path
        for path in files
        if path != "tests/quality/test_dependency_updates.py"
        and "renovate" in (ROOT / path).read_bytes().decode("utf-8", errors="ignore").lower()
    ]
    assert mentions == []


def test_the_tools_file_pins_exactly_just() -> None:
    lines = [
        line
        for line in TOOLS.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.startswith("#")
    ]

    assert len(lines) == 1
    assert re.fullmatch(r"rust-just==\d+\.\d+\.\d+", lines[0])


def test_every_workflow_installs_just_through_the_tools_file() -> None:
    installing = 0
    for path in sorted(WORKFLOWS.glob("*.y*ml")):
        text = path.read_text(encoding="utf-8")
        assert "RUST_JUST_VERSION" not in text, path.name
        for line in text.splitlines():
            if "rust-just" in line:
                assert line.strip() == f"run: {INSTALL}", f"{path.name}: {line.strip()}"
                installing += 1
    assert installing >= 7
