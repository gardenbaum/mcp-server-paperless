"""Guards for the container image and its workflow (decision-28).

The files are read as text: nothing here builds an image (``just image-smoke`` and the ``image``
workflow do), these tests only keep the hardening rules from eroding unnoticed.
"""

import re
from pathlib import Path
from typing import TYPE_CHECKING, cast

import pytest
import yaml

from mcp_server_paperless.settings import ServerSettings
from mcp_server_paperless.tools.selection import ENABLE

if TYPE_CHECKING:
    from syrupy.assertion import SnapshotAssertion

ROOT = Path(__file__).parents[2]
DOCKERFILE = ROOT / "Dockerfile"
WORKFLOW = ROOT / ".github" / "workflows" / "image.yml"

# Docker reads instructions in any case, with flags, and the last of two stages of one name.
FROM = re.compile(
    r"^FROM(?:[ \t]+--\S+)*[ \t]+(?P<ref>[^\s-]\S*)(?:[ \t]+AS[ \t]+(?P<name>\S+))?[ \t]*$",
    re.MULTILINE | re.IGNORECASE,
)
ANY_FROM = re.compile(r"^\s*FROM\b", re.MULTILINE | re.IGNORECASE)
DIGEST = re.compile(r"@sha256:[0-9a-f]{64}$")
SHA_PIN = re.compile(r"^[\w./-]+@[0-9a-f]{40}$")
JOBS = ("build", "e2e", "publish", "tag")
TAG_GATE = (
    "(github.event_name == 'push' || github.event_name == 'workflow_dispatch') && "
    "startsWith(github.ref, 'refs/tags/v')"
)
COPY_SOURCES = {
    "pyproject.toml",
    "uv.lock",
    "README.md",
    "LICENSE",
    "src",
    "/app/.venv",  # --from=builder
}


def mapping(value: object) -> dict[str, object]:
    """The value as a string-keyed mapping; fails the test when it is not one."""
    assert isinstance(value, dict)
    return {str(key): item for key, item in cast("dict[object, object]", value).items()}


def sequence(value: object) -> list[object]:
    """The value as a list; fails the test when it is not one."""
    assert isinstance(value, list)
    return list(cast("list[object]", value))


def workflow() -> dict[str, object]:
    """The parsed image workflow; YAML 1.1 reads the key ``on`` as the boolean True."""
    loaded = mapping(cast("object", yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))))
    loaded["on"] = loaded.pop("True", loaded.get("on"))
    return loaded


def job(name: str) -> dict[str, object]:
    return mapping(mapping(workflow()["jobs"])[name])


def steps(name: str) -> list[dict[str, object]]:
    return [mapping(step) for step in sequence(job(name)["steps"])]


def stage(name: str) -> str:
    """The instructions of one Dockerfile stage, without comments; fails when it is missing."""
    text = DOCKERFILE.read_text(encoding="utf-8")
    found = list(FROM.finditer(text))
    names = [str(match["name"]).lower() for match in found]
    assert len(found) == len(ANY_FROM.findall(text)), "a FROM line these guards cannot read"
    assert len(set(names)) == len(names), "two stages of one name"
    assert name in names, f"the Dockerfile has no stage {name}"
    number = names.index(name)
    end = found[number + 1].start() if number + 1 < len(found) else len(text)
    return re.sub(r"^#.*\n", "", text[found[number].end() + 1 : end], flags=re.MULTILINE)


def instructions(text: str) -> list[str]:
    """Each instruction as one line, with its continuation lines joined."""
    return re.sub(r"\s*\\\n\s*", " ", text).split("\n")


@pytest.mark.decision("decision-28")
def test_every_base_image_is_pinned_by_digest() -> None:
    """Without a comment above it since decision-118: Dependabot reads the reference itself."""
    text = DOCKERFILE.read_text(encoding="utf-8")
    stages = {found["name"] for found in FROM.finditer(text) if found["name"]}
    external = [found for found in FROM.finditer(text) if found["ref"] not in stages]

    assert len(list(FROM.finditer(text))) == len(ANY_FROM.findall(text))
    assert len(external) >= 2  # the uv stage and the python base
    for found in external:
        assert DIGEST.search(found["ref"]), f"{found['ref']} is not pinned by digest"
        assert ":latest" not in found["ref"]


@pytest.mark.decision("decision-28")
def test_the_image_runs_as_a_numeric_non_root_user() -> None:
    text = DOCKERFILE.read_text(encoding="utf-8")
    users = [found[0].split()[1] for found in re.finditer(r"^USER\s+\S+\s*$", text, re.MULTILINE)]

    assert users, "the runtime stage must set USER"
    uid = users[-1].split(":")[0]
    assert uid.isdigit(), "USER is numeric so Kubernetes runAsNonRoot can verify it"
    assert int(uid) >= 1000
    # The last stage is the runtime: nothing after USER may switch back to root.
    assert text.rfind("USER") > text.rfind("FROM")


@pytest.mark.decision("decision-28")
@pytest.mark.decision("decision-37")
def test_the_image_runs_the_http_entrypoint_and_probes_the_port_without_a_route() -> None:
    text = DOCKERFILE.read_text(encoding="utf-8")

    assert re.search(r'^ENTRYPOINT \["mcp-server-paperless-http"\]$', text, re.MULTILINE)
    assert "PAPERLESS_MCP_HTTP_HOST=0.0.0.0" in text
    health = re.search(r"^HEALTHCHECK (?:.*\\\n)*.*$", text, re.MULTILINE)
    assert health, "the image needs a HEALTHCHECK"
    # decision-27: no health route. The probe is a TCP connect, not an HTTP request.
    assert "socket.create_connection" in health[0]
    assert "http" not in health[0].lower().replace("paperless_mcp_http_port", "")


@pytest.mark.decision("decision-38")
def test_the_http_runtime_is_the_default_target() -> None:
    stages = list(FROM.finditer(DOCKERFILE.read_text(encoding="utf-8")))

    assert [found["name"] for found in stages] == ["uv", "builder", "base", "stdio", "runtime"]
    assert [found["ref"] for found in stages[-2:]] == ["base", "base"]
    assert [line for line in instructions(stage("runtime")) if line.startswith("ENTRYPOINT")] == [
        'ENTRYPOINT ["mcp-server-paperless-http"]'
    ]


@pytest.mark.decision("decision-38")
def test_the_stdio_target_is_the_scanned_filesystem_without_the_http_settings() -> None:
    """Only metadata on top of `base`, in both: no layer the scan of the HTTP image has not seen."""
    assert {line.split()[0] for line in instructions(stage("runtime")) if line} == {
        "ENV",
        "USER",
        "EXPOSE",
        "HEALTHCHECK",
        "ARG",
        "LABEL",
        "ENTRYPOINT",
    }
    assert {line.split()[0] for line in instructions(stage("base")) if line} == {
        "ARG",
        "RUN",
        "COPY",
    }
    stdio = [line for line in instructions(stage("stdio")) if line]

    assert stdio == [
        'ENV PATH="/app/.venv/bin:${PATH}" PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1',
        "USER 10001:10001",
        'ENTRYPOINT ["mcp-server-paperless"]',
    ]
    runtime = instructions(stage("runtime"))
    assert stdio[1] in runtime
    assert any(line.startswith(stdio[0]) for line in runtime)


@pytest.mark.decision("decision-38")
def test_the_stdio_target_is_built_and_smoke_tested_but_never_published() -> None:
    build = steps("build")
    target = next(step for step in build if mapping(step.get("with", {})).get("target") == "stdio")
    smoke = next(step for step in build if "image_stdio_smoke.sh" in str(step.get("run")))

    assert build.index(target) < build.index(smoke)
    assert mapping(target["with"])["push"] is False
    assert mapping(target["with"])["load"] is True
    assert "cache-to" not in mapping(target["with"]), "it would replace the cache of the full build"
    assert smoke["run"] == f"scripts/image_stdio_smoke.sh {mapping(target['with'])['tags']}"
    compare = next(step for step in build if "RootFS" in str(step.get("run")))
    assert build.index(target) < build.index(compare)
    layers = "\"$(docker image inspect --format '{{json .RootFS.Layers}}' mcp-server-paperless%s)\""
    assert str(compare["run"]).splitlines() == [
        f"http={layers % ':ci'}",
        f"stdio={layers % '-stdio:ci'}",
        '[[ "$http" == "$stdio" ]]',
    ]
    for step in (target, compare, smoke):
        assert "if" not in step
        assert "continue-on-error" not in step
    for name in ("publish", "tag"):
        assert "stdio" not in yaml.safe_dump(job(name))
        assert not any("target" in mapping(step.get("with", {})) for step in steps(name))
    paths = sequence(mapping(mapping(workflow()["on"])["pull_request"])["paths"])
    assert "scripts/image_stdio_smoke.sh" in paths


@pytest.mark.decision("decision-28")
def test_the_image_bakes_in_no_credentials_and_no_unauthenticated_mode() -> None:
    text = DOCKERFILE.read_text(encoding="utf-8")
    env_lines = " ".join(
        found[0] for found in re.finditer(r"^(?:ENV|ARG)\s.*$", text, re.MULTILINE)
    )

    assert "AUTH_TOKENS" not in env_lines
    assert "PAPERLESS_TOKEN" not in env_lines
    assert "ALLOW_UNAUTHENTICATED_LOOPBACK" not in text
    assert "COPY . " not in text, "copy named paths so .env and .git cannot end up in a layer"


@pytest.mark.decision("decision-28")
def test_dockerignore_keeps_secrets_and_history_out_of_the_build_context() -> None:
    lines = (ROOT / ".dockerignore").read_text(encoding="utf-8").splitlines()

    wanted = (".git", ".env", ".env.*", ".venv", "tests", "docs", "backlog")
    wanted += ("**/.env", "**/.env.*", "**/__pycache__", "**/*.py[cod]")
    for entry in wanted:
        assert entry in lines


@pytest.mark.decision("decision-28")
def test_every_action_in_the_image_workflow_is_pinned_to_a_commit() -> None:
    text = WORKFLOW.read_text(encoding="utf-8")
    uses = [str(step["uses"]) for name in JOBS for step in steps(name) if "uses" in step]

    assert uses
    for ref in uses:
        assert SHA_PIN.fullmatch(ref), f"{ref} is not pinned to a commit SHA"
        assert re.search(
            rf"^\s*-?\s*uses: {re.escape(ref)} # v\d+\.\d+\.\d+$", text, re.MULTILINE
        ), f"{ref}: needs a version comment"


@pytest.mark.decision("decision-28")
def test_the_workflow_never_runs_untrusted_code_with_privileges() -> None:
    text = WORKFLOW.read_text(encoding="utf-8")
    flow = workflow()

    # The daily schedule runs on main, like a push to it.
    assert set(mapping(flow["on"])) == {"schedule", "push", "pull_request", "workflow_dispatch"}
    assert "pull_request_target" not in text
    assert "workflow_run" not in text
    assert flow["permissions"] == {"contents": "read"}
    for name in ("build", "publish"):
        checkout = steps(name)[0]
        assert str(checkout["uses"]).startswith("actions/checkout@")
        assert mapping(checkout["with"])["persist-credentials"] is False


@pytest.mark.decision("decision-112")
def test_the_image_has_the_same_live_suite_gate_as_the_package() -> None:
    text = (ROOT / ".github/workflows/pypi.yml").read_text(encoding="utf-8")
    package = mapping(cast("object", yaml.safe_load(text)))

    assert job("e2e") == mapping(mapping(package["jobs"])["e2e"])


@pytest.mark.decision("decision-28")
def test_only_the_tag_gated_jobs_may_write_packages_or_push() -> None:
    flow = workflow()
    jobs = mapping(flow["jobs"])

    assert set(jobs) == set(JOBS)
    assert "permissions" not in job("build")  # inherits contents: read
    assert job("publish")["permissions"] == {"contents": "read", "packages": "write"}
    assert job("tag")["permissions"] == {"packages": "write"}
    assert job("publish")["needs"] == ["build", "e2e"]
    assert job("tag")["needs"] == "publish"
    assert job("publish")["if"] == job("tag")["if"] == TAG_GATE
    build_text = yaml.safe_dump(job("build"))
    assert "push: true" not in build_text
    assert "login-action" not in build_text
    for step in steps("publish"):
        if str(step.get("uses", "")).startswith("docker/build-push-action@"):
            options = mapping(step["with"])
            assert "cache-to" not in options, "a tag build must not write the shared cache"
            assert options["provenance"] == "mode=max"
            assert options["sbom"] is True
    assert yaml.safe_dump(flow).count("packages: write") == 2


@pytest.mark.decision("decision-28")
def test_publish_scans_and_smoke_tests_the_digest_it_pushed_before_tagging() -> None:
    publish = steps("publish")
    order = [str(step.get("uses") or step.get("name")) for step in publish]
    text = yaml.safe_dump(publish)

    def index(needle: str) -> int:
        return next(i for i, item in enumerate(order) if needle in item)

    assert index("build-push-action") < index("trivy-action") < index("Smoke")
    assert index("Smoke") < index("Record") < index("upload-artifact")
    assert "push-by-digest=true" in text
    assert "imagetools" not in text, "tagging is the tag job's, after every platform passed"
    assert text.count("@${{ steps.push.outputs.digest }}") == 2


@pytest.mark.decision("decision-36")
def test_each_platform_is_built_scanned_and_smoke_tested_on_a_runner_of_its_own() -> None:
    for name in ("build", "publish"):
        strategy = mapping(job(name)["strategy"])
        legs = [mapping(leg) for leg in sequence(mapping(strategy["matrix"])["include"])]

        assert set(mapping(strategy["matrix"])) == {"include"}
        assert legs == [
            {"arch": "amd64", "runner": "ubuntu-24.04"},
            {"arch": "arm64", "runner": "ubuntu-24.04-arm"},
        ]
        assert job(name)["runs-on"] == "${{ matrix.runner }}"
        assert "continue-on-error" not in yaml.safe_dump(job(name))
        builds = [
            mapping(step["with"])
            for step in steps(name)
            if str(step.get("uses", "")).startswith("docker/build-push-action@")
        ]
        assert len(builds) == (2 if name == "build" else 1)  # the stdio target is not published
        assert {str(build["platforms"]) for build in builds} == {"linux/${{ matrix.arch }}"}
        scan = next(s for s in steps(name) if "trivy-action@" in str(s.get("uses")))
        # Trivy takes linux/amd64 from an image index unless told otherwise, on any runner.
        assert mapping(scan["env"]) == {"TRIVY_PLATFORM": "linux/${{ matrix.arch }}"}
        assert {str(build["cache-from"]) for build in builds} == {
            "type=gha,scope=${{ matrix.arch }}"
        }
    assert "qemu" not in WORKFLOW.read_text(encoding="utf-8").lower()


@pytest.mark.decision("decision-36")
def test_the_tag_job_tags_exactly_the_two_scanned_digests() -> None:
    record = next(step for step in steps("publish") if "Record" in str(step.get("name")))
    tag = steps("tag")[-1]
    script = str(tag["run"])

    assert "if" not in record
    assert [str(step.get("uses", step.get("name"))).split("@")[0] for step in steps("tag")] == [
        "docker/setup-buildx-action",
        "docker/login-action",
        "docker/metadata-action",
        "actions/download-artifact",
        "Tag the scanned digests as one image",
    ]
    assert mapping(steps("tag")[3]["with"]) == {
        "pattern": "digest-*",
        "path": "digests",
        "merge-multiple": True,
    }
    assert script.splitlines() == [
        "set -euo pipefail",
        "refs=()",
        "for arch in amd64 arm64; do",
        '  digest="$(cat "digests/$arch")"',
        '  [[ "$digest" =~ ^sha256:[0-9a-f]{64}$ ]]',
        '  refs+=("$IMAGE@$digest")',
        "done",
        """mapfile -t names < <(jq -r '.tags[]' <<< "$DOCKER_METADATA_OUTPUT_JSON")""",
        "((${#names[@]} > 0))",
        'docker buildx imagetools create "${names[@]/#/--tag=}" "${refs[@]}"',
    ]


@pytest.mark.decision("decision-28")
def test_a_tag_publishes_only_a_commit_that_is_on_main() -> None:
    check = next(step for step in steps("publish") if "main" in str(step.get("name", "")))

    assert "merge-base --is-ancestor" in str(check["run"])
    assert "origin/main" in str(check["run"])
    assert mapping(check["env"]) == {"TAGGED_SHA": "${{ github.sha }}"}
    assert "${{" not in str(check["run"]), "no expression inside the script"
    checkout = mapping(steps("publish")[0]["with"])
    assert checkout["fetch-depth"] == 0


@pytest.mark.decision("decision-28")
def test_tags_trigger_only_v_tags_and_pull_requests_only_build() -> None:
    trigger = mapping(workflow()["on"])
    push = mapping(trigger["push"])
    pull_request = mapping(trigger["pull_request"])

    assert push["tags"] == ["v*"]
    assert push["branches"] == ["main"]
    assert set(pull_request) == {"branches", "paths"}
    assert pull_request["branches"] == ["main"]
    paths = sequence(pull_request["paths"])
    for needed in ("Dockerfile", ".dockerignore", ".trivyignore", "uv.lock", "src/**"):
        assert needed in paths


@pytest.mark.decision("decision-28")
def test_the_scan_fails_on_high_and_critical_with_a_reviewed_ignore_file() -> None:
    for name in ("build", "publish"):
        scans = [
            mapping(step["with"])
            for step in steps(name)
            if str(step.get("uses", "")).startswith("aquasecurity/trivy-action@")
        ]
        assert len(scans) == 1, name
        assert scans[0]["severity"] == "HIGH,CRITICAL"
        assert scans[0]["exit-code"] == "1"
        assert scans[0]["trivyignores"] == ".trivyignore"
    assert (ROOT / ".trivyignore").is_file()


@pytest.mark.decision("decision-28")
def test_the_image_workflow_is_separate_from_ci_so_it_never_gates_a_merge() -> None:
    ci = (ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")

    assert "docker/build-push-action" not in ci
    assert workflow()["name"] == "Image"


@pytest.mark.decision("decision-28")
def test_the_base_stage_removes_pip_and_upgrades_os_packages() -> None:
    runtime = stage("base")

    assert "apt-get upgrade -y --no-install-recommends" in runtime
    assert "rm -rf /var/lib/apt/lists/*" in runtime
    for leftover in ("site-packages/pip*", "/ensurepip", "/usr/local/bin/pip"):
        assert leftover in runtime, f"{leftover} is not removed from the runtime image"
    assert "pip install" not in runtime


@pytest.mark.decision("decision-28")
def test_build_arguments_come_last_so_a_tag_build_reuses_the_scanned_layers() -> None:
    # Except APT_REFRESH, on purpose: the package upgrade is rebuilt once a day, also for a tag,
    # whose pushed digest is scanned again before it gets a version tag.
    runtime = (stage("base") + stage("runtime")).replace("\nARG APT_REFRESH=none", "")
    first_arg = runtime.index("\nARG ")

    assert "RUN" not in runtime[first_arg:], "an ARG before a RUN changes that layer's cache key"
    assert "COPY" not in runtime[first_arg:]


@pytest.mark.decision("decision-28")
def test_the_dockerfile_has_no_floating_frontend_and_copies_only_allowed_sources() -> None:
    text = DOCKERFILE.read_text(encoding="utf-8")

    for found in re.finditer(r"^# syntax=(\S+)", text, re.MULTILINE):
        assert DIGEST.search(found[1]), "a syntax directive must be pinned by digest"
    sources: set[str] = set()
    for line in re.finditer(r"^(?:COPY|ADD)\s+(?P<args>.*?)(?<!\\)$", text, re.MULTILINE):
        words = [w for w in line["args"].split() if not w.startswith("--")]
        assert not re.match(r"^ADD\b", line[0]), "ADD can fetch URLs; use COPY"
        sources.update(words[:-1])
    assert sources
    assert sources <= COPY_SOURCES, sources - COPY_SOURCES


def without_pins(value: object) -> object:
    """The value with the commit of every action left out, so a Dependabot bump is no change."""
    if isinstance(value, dict):
        return {
            key: str(item).partition("@")[0] if key == "uses" else without_pins(item)
            for key, item in mapping(cast("object", value)).items()
        }
    if isinstance(value, list):
        return [without_pins(item) for item in sequence(cast("object", value))]
    return value


@pytest.mark.decision("decision-36")
def test_the_workflow_is_exactly_the_reviewed_one(snapshot: SnapshotAssertion) -> None:
    """Any added condition, changed scan, smoke, record or tag step shows up as a diff."""
    assert without_pins(workflow()) == snapshot


@pytest.mark.decision("decision-36")
def test_both_jobs_that_name_the_tags_name_the_same_ones() -> None:
    meta = [
        mapping(step["with"])
        for name in ("publish", "tag")
        for step in steps(name)
        if str(step.get("uses", "")).startswith("docker/metadata-action@")
    ]

    assert len(meta) == 2
    assert meta[0] == meta[1]


@pytest.mark.decision("decision-28")
def test_the_image_takes_the_toolsets_from_the_environment_the_server_guide_names() -> None:
    """The guide (PLMCP-82) says to set the variable on the container; the image sets none."""
    variable = f"{ServerSettings.model_config.get('env_prefix', '')}toolsets".upper()

    assert variable == "PAPERLESS_MCP_TOOLSETS"
    assert variable not in DOCKERFILE.read_text(encoding="utf-8")
    assert f"{variable}=" in ENABLE
    assert "recreate the container" in ENABLE


@pytest.mark.decision("decision-38")
def test_the_stdio_image_needs_the_toolsets_passed_in_and_the_guide_says_so() -> None:
    """Over stdio (`docker run -i`, the Docker MCP Catalog) nothing reaches the container itself."""
    page = (Path(__file__).parents[2] / "docs" / "container.md").read_text(encoding="utf-8")
    stdio = page.split("`docker run` (in the Docker MCP Catalog")[0].rsplit("docker run --rm -i", 1)

    assert len(stdio) == 2, "docs/container.md shows the stdio docker run"
    assert "-e PAPERLESS_MCP_TOOLSETS=" in page
    assert "docker run -i: -e" in ENABLE


@pytest.mark.decision("decision-28")
def test_the_package_upgrade_is_never_older_than_the_day_of_the_build() -> None:
    """A build cache kept a libzstd1 that Debian had fixed, and the scan failed (2026-11-26)."""
    upgrade = next(line for line in instructions(stage("base")) if "apt-get upgrade" in line)
    assert "${APT_REFRESH}" in upgrade
    builds = [
        mapping(step["with"])
        for name in ("build", "publish")
        for step in steps(name)
        if str(step.get("uses", "")).startswith("docker/build-push-action@")
    ]
    assert len(builds) == 3  # the image, the stdio target and the published one
    for build in builds:
        assert "APT_REFRESH=${{ steps.day.outputs.day }}" in str(build["build-args"])
    for name in ("build", "publish"):
        day = next(step for step in steps(name) if step.get("id") == "day")
        assert "date -u +%F" in str(day["run"])
    assert mapping(workflow()["on"])["schedule"] == [{"cron": "23 5 * * *"}]
