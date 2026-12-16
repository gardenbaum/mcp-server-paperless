"""Guards for the pull request that raises the plugin manifests after a release (decision-118).

``scripts/plugin_pin.py`` is tested directly; the workflow is read as text and YAML. Nothing here
pushes or opens a pull request: whether the workflow does is seen at the next release.
"""

import io
import json
import re
from pathlib import Path
from typing import cast

import plugin_pin
import pytest
import yaml

ROOT = Path(__file__).parents[2]
WORKFLOW = ROOT / ".github" / "workflows" / "plugin-pin.yml"
CI = ROOT / ".github" / "workflows" / "ci.yml"
PINNED = re.compile(r"[\w./-]+@[0-9a-f]{40}")
MANIFESTS = ("plugin/.claude-plugin/plugin.json", "plugin/.cursor-plugin/plugin.json")

# The scripts the workflow must run, word for word: one `|| true` would disarm a check.
ON_MAIN = """\
git fetch --no-tags origin '+refs/heads/main:refs/remotes/origin/main'
git merge-base --is-ancestor "$TAGGED_SHA" origin/main
"""
TAKE_VERSION = """\
version="$(uv run --no-project python scripts/plugin_pin.py version "$TAG")"
echo "version=$version" >> "$GITHUB_OUTPUT"
"""
WAIT = """\
while [ "$SECONDS" -lt 900 ]; do
  if curl --fail --silent --max-time 10 --output /dev/null \
"https://pypi.org/pypi/mcp-server-paperless/$VERSION/json"; then
    exit 0
  fi
  sleep 10
done
echo "PyPI does not serve mcp-server-paperless $VERSION after 15 minutes" >&2
exit 1
"""
RAISE = """\
uv run --no-project python scripts/plugin_pin.py raise "$VERSION"
if git diff --quiet; then
  echo "The manifests already pin $VERSION." >> "$GITHUB_STEP_SUMMARY"
else
  echo "changed=true" >> "$GITHUB_OUTPUT"
fi
"""
PUSH = """\
git config user.name "github-actions[bot]"
git config user.email "41898282+github-actions[bot]@users.noreply.github.com"
git switch --create "$BRANCH"
git commit --all --message "chore(plugin): pin mcp-server-paperless $VERSION"
git push "https://x-access-token:${GH_TOKEN}@github.com/${GITHUB_REPOSITORY}.git" "$BRANCH"
"""
OPEN = """\
compare="$GITHUB_SERVER_URL/$GITHUB_REPOSITORY/compare/main...$BRANCH?expand=1"
title="chore(plugin): pin mcp-server-paperless $VERSION"
body="Raises version and pin of both plugin manifests to the release $VERSION (decision-118)."
if ! gh pr create --base main --head "$BRANCH" --title "$title" --body "$body"; then
  echo "The branch is pushed, but the pull request could not be opened." >&2
  echo "Allow GitHub Actions to create pull requests, or open it yourself: $compare" >&2
  exit 1
fi
gh workflow run ci.yml --ref "$BRANCH"
gh pr merge "$BRANCH" --auto --squash
"""

pytestmark = pytest.mark.decision("decision-118")


def mapping(value: object) -> dict[str, object]:
    """The value as a string-keyed mapping; fails the test when it is not one."""
    assert isinstance(value, dict)
    return {str(key): item for key, item in cast("dict[object, object]", value).items()}


def workflow(path: Path = WORKFLOW) -> dict[str, object]:
    """A parsed workflow; YAML 1.1 reads the key ``on`` as the boolean True."""
    loaded = mapping(cast("object", yaml.safe_load(path.read_text(encoding="utf-8"))))
    loaded["on"] = loaded.pop("True", loaded.get("on"))
    return loaded


def steps() -> list[dict[str, object]]:
    jobs = mapping(workflow()["jobs"])
    assert list(jobs) == ["pin"]
    return [mapping(step) for step in cast("list[object]", mapping(jobs["pin"])["steps"])]


def scripts() -> list[str]:
    return [str(step["run"]) for step in steps() if "run" in step]


def manifest(version: str) -> str:
    return json.dumps(
        {
            "name": "mcp-server-paperless",
            "version": version,
            "mcpServers": {
                "paperless": {"command": "uvx", "args": [f"mcp-server-paperless=={version}"]}
            },
        },
        indent=2,
    )


def run_main(argv: list[str], root: Path) -> tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    code = plugin_pin.main(argv, root=root, out=out, err=err)
    return code, out.getvalue(), err.getvalue()


def checkout(root: Path, version: str) -> None:
    for name in MANIFESTS:
        path = root / name
        path.parent.mkdir(parents=True)
        _ = path.write_text(manifest(version) + "\n", encoding="utf-8")


def test_raise_writes_the_version_and_the_pin_and_nothing_else() -> None:
    raised = plugin_pin.raise_pin(manifest("0.5.1"), "1.20.3")

    assert raised == manifest("1.20.3")


def test_the_real_manifests_have_exactly_one_version_and_one_pin_to_raise() -> None:
    for name in MANIFESTS:
        text = (ROOT / name).read_text(encoding="utf-8")
        raised = mapping(cast("object", json.loads(plugin_pin.raise_pin(text, "98.76.54"))))
        current = str(mapping(cast("object", json.loads(text)))["version"])

        entry = mapping(mapping(raised["mcpServers"])["paperless"])
        assert raised["version"] == "98.76.54"
        assert entry["args"] == ["mcp-server-paperless==98.76.54"]
        # Nothing else changed: writing the old release back gives the file as it was.
        assert plugin_pin.raise_pin(json.dumps(raised), "0.0.0") != text
        assert plugin_pin.raise_pin(plugin_pin.raise_pin(text, "98.76.54"), current) == text


@pytest.mark.parametrize(
    "text",
    [
        '{"version": "0.5.1"}',
        '{"args": ["mcp-server-paperless==0.5.1"]}',
        '{"version": "0.5.1", "other": {"version": "0.5.1"}, "a": "mcp-server-paperless==0.5.1"}',
        '{"version": "0.5.1", "a": "mcp-server-paperless==0.5.1 mcp-server-paperless==0.5.1"}',
        '{"version": "0.5.1rc1", "a": "mcp-server-paperless==0.5.1"}',
    ],
)
def test_raise_refuses_a_manifest_without_exactly_one_version_and_one_pin(text: str) -> None:
    with pytest.raises(plugin_pin.PinError, match="exactly one"):
        _ = plugin_pin.raise_pin(text, "1.2.3")


@pytest.mark.parametrize("version", ["1.2", "1.2.3rc1", "1.2.3.post1", "v1.2.3", "1.2.3 ", ""])
def test_raise_refuses_anything_but_a_plain_version(version: str) -> None:
    with pytest.raises(plugin_pin.PinError, match="not a plain release version"):
        _ = plugin_pin.raise_pin(manifest("0.5.1"), version)


@pytest.mark.parametrize(
    ("tag", "version"),
    [
        ("v1.2.3", "1.2.3"),
        ("v10.0.12", "10.0.12"),
        # A pre-release, a post-release and anything else reach no plugin user: no version.
        ("v1.2.3-rc.1", ""),
        ("v1.2.3rc1", ""),
        ("v1.2.3.post1", ""),
        ("1.2.3", ""),
        ("v1.2", ""),
        ("vnext", ""),
    ],
)
def test_only_a_plain_version_tag_names_a_release_for_the_plugin(tag: str, version: str) -> None:
    assert plugin_pin.release_of(tag) == version


def test_the_version_command_prints_the_release_or_an_empty_line(tmp_path: Path) -> None:
    assert run_main(["version", "v1.2.3"], tmp_path) == (0, "1.2.3\n", "")
    assert run_main(["version", "v1.2.3-rc.1"], tmp_path) == (0, "\n", "")


def test_the_raise_command_rewrites_both_manifests(tmp_path: Path) -> None:
    checkout(tmp_path, "0.5.1")

    code, out, err = run_main(["raise", "0.6.0"], tmp_path)

    assert (code, err) == (0, "")
    assert out.splitlines() == [f"{name}: 0.6.0" for name in MANIFESTS]
    for name in MANIFESTS:
        assert (tmp_path / name).read_text(encoding="utf-8") == manifest("0.6.0") + "\n"


def test_the_raise_command_changes_no_file_when_one_manifest_is_refused(tmp_path: Path) -> None:
    checkout(tmp_path, "0.5.1")
    broken = tmp_path / MANIFESTS[1]
    _ = broken.write_text('{"version": "0.5.1"}\n', encoding="utf-8")

    code, out, err = run_main(["raise", "0.6.0"], tmp_path)

    assert (code, out) == (1, "")
    assert MANIFESTS[1] in err
    assert "exactly one" in err
    assert (tmp_path / MANIFESTS[0]).read_text(encoding="utf-8") == manifest("0.5.1") + "\n"


def test_the_raise_command_refuses_a_version_that_is_not_plain(tmp_path: Path) -> None:
    checkout(tmp_path, "0.5.1")

    code, _, err = run_main(["raise", "0.6.0rc1"], tmp_path)

    assert code == 1
    assert "not a plain release version" in err


def test_the_workflow_runs_only_on_version_tags() -> None:
    loaded = workflow()

    # workflow_dispatch: release.yml starts it on the tag (decision-121).
    assert loaded["on"] == {"push": {"tags": ["v*"]}, "workflow_dispatch": None}
    assert "pull_request_target" not in WORKFLOW.read_text(encoding="utf-8")
    assert loaded["permissions"] == {"contents": "read"}
    # A dispatch on a branch named like a version must not pin that branch (decision-121).
    assert mapping(mapping(loaded["jobs"])["pin"])["if"] == "startsWith(github.ref, 'refs/tags/v')"


def test_the_job_may_push_a_branch_open_a_pull_request_and_start_ci_and_nothing_more() -> None:
    job = mapping(mapping(workflow()["jobs"])["pin"])

    assert job["permissions"] == {
        "contents": "write",
        "pull-requests": "write",
        "actions": "write",
    }
    assert "environment" not in job


def test_every_action_is_pinned_and_no_checkout_keeps_its_token() -> None:
    used = [step for step in steps() if "uses" in step]

    assert [str(step["uses"]).partition("@")[0] for step in used] == [
        "actions/checkout",
        "astral-sh/setup-uv",
    ]
    for step in used:
        assert PINNED.fullmatch(str(step["uses"])), step["uses"]
    assert mapping(used[0]["with"]) == {
        "ref": "main",
        "fetch-depth": 0,
        "persist-credentials": False,
    }


def test_the_workflow_runs_exactly_these_scripts_in_this_order() -> None:
    assert scripts() == [ON_MAIN, TAKE_VERSION, WAIT, RAISE, PUSH, OPEN]


def test_nothing_after_the_version_runs_for_a_tag_that_is_no_plain_release() -> None:
    found = {str(step["run"]): step for step in steps() if "run" in step}

    assert "if" not in found[ON_MAIN]
    assert "if" not in found[TAKE_VERSION]
    assert found[WAIT]["if"] == "steps.version.outputs.version != ''"
    assert found[RAISE]["if"] == "steps.version.outputs.version != ''"
    assert found[PUSH]["if"] == "steps.raise.outputs.changed == 'true'"
    assert found[OPEN]["if"] == "steps.raise.outputs.changed == 'true'"


def test_only_the_push_and_the_pull_request_step_have_the_token() -> None:
    for step in steps():
        env = mapping(step.get("env", {}))
        has_token = "GH_TOKEN" in env
        assert has_token == (step.get("run") in {PUSH, OPEN}), step.get("name")
        if has_token:
            assert env["GH_TOKEN"] == "${{ github.token }}"
        # No expression is pasted into a script: every value arrives through the environment.
        assert "${{" not in str(step.get("run", ""))


def test_the_pull_request_merges_only_through_auto_merge_after_the_required_checks() -> None:
    """Never a direct merge: `--auto` leaves it to the branch protection of main."""
    merging = [line for script in scripts() for line in script.splitlines() if "merge" in line]

    assert merging == [
        'git merge-base --is-ancestor "$TAGGED_SHA" origin/main',
        'gh pr merge "$BRANCH" --auto --squash',
    ]
    assert "--admin" not in WORKFLOW.read_text(encoding="utf-8")


def test_ci_can_be_started_for_the_branch_the_workflow_pushes() -> None:
    """A pull request opened with the workflow token starts no workflow by itself."""
    triggers = mapping(workflow(CI)["on"])

    assert "workflow_dispatch" in triggers
    assert mapping(triggers["push"]) == {"branches": ["main"]}
    assert mapping(triggers["pull_request"]) == {"branches": ["main"]}
