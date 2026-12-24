"""Every repository file a mutation run's tests read is copied into mutants/ (PLMCP-141).

mutmut copies the source paths, tests/, pyproject.toml, the lock file and `also_copy` into
mutants/ and runs pytest there. A test that reads any other repository file stops the baseline
run with FileNotFoundError, so the weekly job fails before it scores a single mutant.

The check finds the paths tests build from `Path(__file__).parents[k]` (directly or through a
module-level name bound to it) followed by string literals joined with `/`.
"""

import ast
import subprocess
import sys
import tomllib
from pathlib import Path, PurePosixPath
from typing import cast

ROOT = Path(__file__).resolve().parents[2]
TESTS = ROOT / "tests"
# Copied by mutmut whatever the configuration says (mutmut/configuration.py).
MUTMUT_DEFAULTS = ("tests/", "pyproject.toml", "uv.lock", "setup.cfg")


def mutmut_config() -> dict[str, list[str]]:
    with (ROOT / "pyproject.toml").open("rb") as handle:
        return cast("dict[str, list[str]]", tomllib.load(handle)["tool"]["mutmut"])


def copied() -> list[PurePosixPath]:
    config = mutmut_config()
    entries = [*config["source_paths"], *config["also_copy"], *MUTMUT_DEFAULTS]
    return [PurePosixPath(entry.rstrip("/")) for entry in entries]


def mutation_tests() -> list[Path]:
    """The test modules a mutation run imports: tests/ minus the --ignore'd directories."""
    ignored = [
        TESTS.parent / argument.removeprefix("--ignore=")
        for argument in mutmut_config()["pytest_add_cli_args"]
        if argument.startswith("--ignore=")
    ]
    return [
        path
        for path in sorted(TESTS.rglob("*.py"))
        if not any(path.is_relative_to(directory) for directory in ignored)
    ]


def parents_level(node: ast.expr) -> int | None:
    """The level k of `Path(__file__)[.resolve()].parents[k]`, else None."""
    match node:
        case ast.Subscript(
            value=ast.Attribute(value=base, attr="parents"), slice=ast.Constant(value=int(level))
        ):
            pass
        case _:
            return None
    match base:
        case ast.Call(func=ast.Attribute(value=inner, attr="resolve"), args=[]):
            base = inner
        case _:
            pass
    match base:
        case ast.Call(func=ast.Name(id="Path"), args=[ast.Name(id="__file__")]):
            return level
        case _:
            return None


def literal_chain(node: ast.expr) -> tuple[ast.expr, list[str]]:
    """Split `base / "a" / "b"` into its base and ["a", "b"]."""
    parts: list[str] = []
    while (
        isinstance(node, ast.BinOp)
        and isinstance(node.op, ast.Div)
        and isinstance(node.right, ast.Constant)
        and isinstance(node.right.value, str)
    ):
        parts.insert(0, node.right.value)
        node = node.left
    return node, parts


def repository_paths(module: Path) -> list[PurePosixPath]:
    tree = ast.parse(module.read_text(encoding="utf-8"))
    root_level = len(module.relative_to(ROOT).parents) - 1
    # Module-level names bound to a repository directory, e.g. ROOT = Path(__file__).parents[1].
    roots: dict[str, PurePosixPath] = {}
    for statement in tree.body:
        if isinstance(statement, ast.Assign) and len(statement.targets) == 1:
            target = statement.targets[0]
            base, parts = literal_chain(statement.value)
            level = parents_level(base)
            if isinstance(target, ast.Name) and level is not None and level == root_level:
                roots[target.id] = PurePosixPath(*parts) if parts else PurePosixPath()
    # Only whole chains: `ROOT / "docs" / "tools.md"` and not its inner `ROOT / "docs"`.
    inner = {
        id(node.left)
        for node in ast.walk(tree)
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Div)
    }
    found: list[PurePosixPath] = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.expr) or id(node) in inner:
            continue
        base, parts = literal_chain(node)
        if not parts:
            continue
        if isinstance(base, ast.Name) and base.id in roots:
            found.append(roots[base.id].joinpath(*parts))
        elif parents_level(base) == root_level:
            found.append(PurePosixPath(*parts))
    return found


def is_copied(path: PurePosixPath, copies: list[PurePosixPath]) -> bool:
    return any(path == copy or path.is_relative_to(copy) for copy in copies)


def test_the_check_sees_the_repository_paths_tests_build() -> None:
    paths = {path for module in mutation_tests() for path in repository_paths(module)}

    assert PurePosixPath("docs/vendor/paperless/openapi.json") in paths
    assert PurePosixPath(".github/workflows/ci.yml") in paths


def test_a_file_outside_the_copy_set_is_reported() -> None:
    assert not is_copied(PurePosixPath(".github/workflows/ci.yml"), [PurePosixPath("src")])
    assert is_copied(PurePosixPath("src/a.py"), [PurePosixPath("src")])


def test_every_repository_file_a_mutation_run_reads_is_copied() -> None:
    copies = copied()
    missing = sorted(
        f"{module.relative_to(ROOT)}: {path}"
        for module in mutation_tests()
        for path in repository_paths(module)
        if not is_copied(path, copies) and (ROOT / path).exists()
    )

    assert missing == []


def test_a_file_entry_lands_in_a_directory_an_earlier_entry_copied() -> None:
    # mutmut copies a file entry with shutil.copy2 and creates no parent directory for it.
    entries = mutmut_config()["also_copy"]
    homeless = [
        entry
        for index, entry in enumerate(entries)
        if (ROOT / entry).is_file()
        and len(PurePosixPath(entry).parents) > 1
        and not any(
            PurePosixPath(entry).is_relative_to(PurePosixPath(earlier.rstrip("/")))
            or PurePosixPath(earlier.rstrip("/")).is_relative_to(PurePosixPath(entry).parent)
            for earlier in entries[:index]
        )
    ]

    assert homeless == []


def test_the_weekly_job_has_time_for_every_mutant() -> None:
    # Measured on ubuntu-latest (2026-12-23): 22 472 of 43 125 mutants in the first 150 minutes,
    # so the whole run takes about five hours. GitHub ends a hosted job after 360 minutes.
    workflow = (ROOT / ".github" / "workflows" / "mutation.yml").read_text(encoding="utf-8")
    minutes = int(workflow.split("timeout-minutes: ")[1].split()[0])

    assert 330 <= minutes <= 360


def test_a_mutant_cannot_take_the_runner_down_with_it() -> None:
    # Twice the run stopped at about 22 600 mutants when the hosted runner "lost communication":
    # a mutant that allocates without end starves it of memory. Each process of the run gets a
    # bounded address space, so such a mutant fails with MemoryError and counts as killed.
    workflow = (ROOT / ".github" / "workflows" / "mutation.yml").read_text(encoding="utf-8")

    assert "ulimit -v " in workflow.split("just mutation")[0].rsplit("- name:", 1)[1]


def test_a_hanging_mutant_gives_up_its_worker_within_75_minutes() -> None:
    # mutmut stops a mutant after (estimated test time + timeout_constant) * timeout_multiplier
    # seconds of wall time. The __init__ mutants of the client and upload services run about
    # 1 400 s of tests; with mutmut's default multiplier of 15 a hanging one held its worker for
    # over five hours, and six of ten shards ran out of time (PLMCP-142). A surviving mutant took
    # up to 1.7 times its estimate on a loaded runner, so the multiplier keeps a margin above that.
    with (ROOT / "pyproject.toml").open("rb") as handle:
        mutmut = cast("dict[str, float]", tomllib.load(handle)["tool"]["mutmut"])
    multiplier = mutmut.get("timeout_multiplier", 15.0)
    constant = mutmut.get("timeout_constant", 1.0)

    assert (1400 + constant) * multiplier <= 75 * 60
    # Yet a mutant of a test set measured at one second still gets half a minute.
    assert (1 + constant) * multiplier >= 30


TWICE = """
import sys, pytest
class Ids:
    def __init__(self): self.ids = []
    def pytest_collection_finish(self, session): self.ids = [i.nodeid for i in session.items]
args = ["--collect-only", "-q", "--no-cov", "-n", "0", "-p", "no:cacheprovider", *sys.argv[1:]]
first, second = Ids(), Ids()
pytest.main(args, plugins=[first])
pytest.main(args, plugins=[second])
for nodeid in sorted(set(first.ids) ^ set(second.ids)):
    print("CHANGED", nodeid)
"""


def test_every_test_of_a_mutation_run_keeps_its_id_in_a_second_session() -> None:
    # mutmut records the tests of each function in one pytest session and selects them by id in
    # the next sessions of the same process; an id that changes there is "not found" (exit 4) and
    # stops a shard of the weekly run (PLMCP-142).
    ignored = [a for a in mutmut_config()["pytest_add_cli_args"] if a.startswith("--ignore=")]
    result = subprocess.run(  # noqa: S603 -- this interpreter and a script of this file
        [sys.executable, "-c", TWICE, *ignored, "-m", "not e2e", "tests"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )

    changed = [line for line in result.stdout.splitlines() if line.startswith("CHANGED ")]
    assert changed == []
