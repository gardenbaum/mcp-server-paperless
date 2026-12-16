"""Guards for the release workflow (decision-121): a release by hand, only on what passed.

The workflow is read as YAML. Nothing here pushes a tag or creates a release: whether the workflow
does is seen at the next release.
"""

import re
from pathlib import Path
from typing import cast

import pytest
import yaml

ROOT = Path(__file__).parents[2]
FLOWS = ROOT / ".github" / "workflows"
WORKFLOW = FLOWS / "release.yml"
NOTES = ROOT / "docs" / "releases"
PINNED = re.compile(r"[\w./-]+@[0-9a-f]{40}")
# The workflows a pushed version tag starts; a tag pushed with the workflow token starts none.
PUBLISHING = ("pypi.yml", "image.yml", "registry.yml", "plugin-pin.yml")

# The scripts the workflow must run, word for word and in this order: one `|| true` would disarm
# a check.
INPUTS = """\
if [[ ! "$VERSION" =~ ^v[0-9]+\\.[0-9]+\\.[0-9]+(-(a|b|rc)\\.?[0-9]+)?$ ]]; then
  echo "::error::$VERSION is no version tag like v1.2.3 or v1.2.3-rc.1" >&2
  exit 1
fi
if [[ ! "$COMMIT" =~ ^[0-9a-f]{40}$ ]]; then
  echo "::error::$COMMIT is no full commit sha" >&2
  exit 1
fi
"""
ON_MAIN = """\
git fetch --no-tags origin '+refs/heads/main:refs/remotes/origin/main'
git merge-base --is-ancestor "$COMMIT" origin/main
"""
NEW_TAG = """\
if git ls-remote --exit-code --tags origin "refs/tags/$VERSION"; then
  echo "::error::the tag $VERSION exists already" >&2
  exit 1
fi
"""
HAS_NOTES = """\
if [[ ! -s "docs/releases/$VERSION.md" ]]; then
  echo "::error::docs/releases/$VERSION.md is missing or empty on $COMMIT" >&2
  exit 1
fi
"""
PASSED = """\
# Not `--status success`: with a commit GitHub's filter finds no run.
passed="$(gh run list --workflow e2e-full.yml --commit "$COMMIT" --limit 100 \\
  --json conclusion --jq 'map(select(.conclusion == "success")) | length')"
if [[ "$passed" -lt 1 ]]; then
  echo "::error::no passed run of e2e-full.yml on $COMMIT" >&2
  exit 1
fi
"""
TAG = """\
git config user.name "github-actions[bot]"
git config user.email "41898282+github-actions[bot]@users.noreply.github.com"
git tag --annotate "$VERSION" --message "$VERSION" "$COMMIT"
git push "https://x-access-token:${GH_TOKEN}@github.com/${GITHUB_REPOSITORY}.git" \\
  "refs/tags/$VERSION"
"""
RELEASE = """\
prerelease=()
if [[ "$VERSION" == *-* ]]; then
  prerelease=(--prerelease)
fi
gh release create "$VERSION" --verify-tag --title "$VERSION" \\
  --notes-file "docs/releases/$VERSION.md" "${prerelease[@]}"
"""
PUBLISH = """\
for flow in pypi.yml image.yml registry.yml plugin-pin.yml; do
  gh workflow run "$flow" --ref "$VERSION"
done
"""

pytestmark = pytest.mark.decision("decision-121")


def mapping(value: object) -> dict[str, object]:
    """The value as a string-keyed mapping; fails the test when it is not one."""
    assert isinstance(value, dict)
    return {str(key): item for key, item in cast("dict[object, object]", value).items()}


def workflow(path: Path = WORKFLOW) -> dict[str, object]:
    """A parsed workflow; YAML 1.1 reads the key ``on`` as the boolean True."""
    loaded = mapping(cast("object", yaml.safe_load(path.read_text(encoding="utf-8"))))
    loaded["on"] = loaded.pop("True", loaded.get("on"))
    return loaded


def job() -> dict[str, object]:
    jobs = mapping(workflow()["jobs"])
    assert list(jobs) == ["release"]
    return mapping(jobs["release"])


def steps() -> list[dict[str, object]]:
    return [mapping(step) for step in cast("list[object]", job()["steps"])]


def scripts() -> list[str]:
    return [str(step["run"]) for step in steps() if "run" in step]


def test_the_workflow_is_only_started_by_hand_with_a_version_and_a_commit() -> None:
    loaded = workflow()
    inputs = mapping(mapping(mapping(loaded["on"])["workflow_dispatch"])["inputs"])

    assert set(mapping(loaded["on"])) == {"workflow_dispatch"}
    assert set(inputs) == {"version", "commit"}
    for name in inputs:
        assert mapping(inputs[name])["required"] is True
        assert mapping(inputs[name])["type"] == "string"
    assert loaded["permissions"] == {"contents": "read"}
    assert mapping(loaded["concurrency"]) == {"group": "release", "cancel-in-progress": False}


def test_the_job_may_push_the_tag_create_the_release_and_start_workflows_and_nothing_more() -> None:
    assert job()["permissions"] == {"contents": "write", "actions": "write"}
    assert "environment" not in job()
    assert mapping(job()["env"]) == {
        "VERSION": "${{ inputs.version }}",
        "COMMIT": "${{ inputs.commit }}",
    }


def test_every_action_is_pinned_and_the_checkout_keeps_no_token() -> None:
    used = [step for step in steps() if "uses" in step]

    assert [str(step["uses"]).partition("@")[0] for step in used] == ["actions/checkout"]
    assert PINNED.fullmatch(str(used[0]["uses"]))
    assert mapping(used[0]["with"]) == {
        "ref": "${{ inputs.commit }}",
        "fetch-depth": 0,
        "persist-credentials": False,
    }


def test_the_workflow_runs_exactly_these_scripts_in_this_order() -> None:
    """Every check comes before the tag: a refused release leaves nothing behind."""
    assert scripts() == [INPUTS, ON_MAIN, NEW_TAG, HAS_NOTES, PASSED, TAG, RELEASE, PUBLISH]
    assert [str(step.get("uses", "run")).partition("@")[0] for step in steps()][:2] == [
        "run",
        "actions/checkout",
    ]


def test_no_step_is_skipped_or_soft_failed_and_only_github_steps_have_the_token() -> None:
    for item in [job(), *steps()]:
        assert "continue-on-error" not in item
        assert "if" not in item
    for step in steps():
        env = mapping(step.get("env", {}))
        has_token = "GH_TOKEN" in env
        assert has_token == (step.get("run") in {PASSED, TAG, RELEASE, PUBLISH}), step.get("name")
        if has_token:
            assert env == {"GH_TOKEN": "${{ github.token }}", "GH_REPO": "${{ github.repository }}"}
        # No expression is pasted into a script: every value arrives through the environment.
        assert "${{" not in str(step.get("run", ""))


def test_the_release_starts_every_workflow_a_pushed_tag_starts() -> None:
    started = {
        path.name
        for path in FLOWS.glob("*.yml")
        if "tags" in mapping(mapping(workflow(path)["on"]).get("push") or {})
    }

    assert started == set(PUBLISHING)
    assert f"for flow in {' '.join(PUBLISHING)}; do" in PUBLISH


@pytest.mark.parametrize("name", PUBLISHING)
def test_every_publishing_workflow_can_be_started_on_a_tag(name: str) -> None:
    triggers = mapping(workflow(FLOWS / name)["on"])

    assert "workflow_dispatch" in triggers
    assert triggers["workflow_dispatch"] is None, "no inputs: the tag is the ref it runs on"
    text = (FLOWS / name).read_text(encoding="utf-8")
    assert "github.event_name == 'push' && startsWith" not in text


def test_the_release_notes_are_kept_in_the_repository() -> None:
    notes = sorted(path.name for path in NOTES.glob("v*.md"))

    assert notes
    assert all(re.fullmatch(r"v\d+\.\d+\.\d+(-[0-9A-Za-z.]+)?\.md", name) for name in notes)


@pytest.mark.parametrize(
    ("version", "valid"),
    [
        ("v1.2.3", True),
        ("v10.0.12", True),
        ("v1.2.3-rc.1", True),
        ("v1.2.3-a1", True),
        ("v1.2.3-b.2", True),
        # pypi.yml and registry.yml refuse these: the tag and release must not exist either.
        ("v1.2.3-foo", False),
        ("v1.2.3-rc.x", False),
        ("v1.2.3.post1", False),
        ("1.2.3", False),
        ("v1.2", False),
    ],
)
def test_only_a_version_the_publishing_workflows_take_passes_the_inputs(
    version: str, *, valid: bool
) -> None:
    # The pattern is plain ERE: bash's =~ and Python's re read it the same way.
    pattern = re.search(r"=~ (\S+) \]\]", INPUTS)
    assert pattern is not None

    assert (re.fullmatch(pattern.group(1), version) is not None) is valid
