"""The unit tests split over CI jobs (scripts/ci_scope.py `split`, `--unit-shard K/N`)."""

from pathlib import Path
from typing import cast

import ci_scope
import pytest
import yaml

CI = Path(__file__).parents[2] / ".github" / "workflows" / "ci.yml"

pytestmark = pytest.mark.decision("decision-124")

TESTS = [(f"tests/test_m.py::test_{n}", None) for n in range(7)]


def test_every_test_lands_in_exactly_one_shard_in_turn() -> None:
    assert ci_scope.split(TESTS, count=3) == [1, 2, 3, 1, 2, 3, 1]


def test_a_group_stays_on_one_shard_and_groups_spread_over_the_shards() -> None:
    tests = [
        ("tests/a.py::test_1", "beta"),
        ("tests/b.py::test_1", None),
        ("tests/a.py::test_2", "beta"),
        ("tests/c.py::test_1", "alpha"),
        ("tests/c.py::test_2", "alpha"),
        ("tests/b.py::test_2", None),
    ]

    shards = ci_scope.split(tests, count=2)

    # alpha first, beta second (by name); the ungrouped tests alternate.
    assert shards == [2, 1, 2, 1, 1, 2]


def test_one_shard_runs_everything() -> None:
    assert ci_scope.split(TESTS, count=1) == [1] * 7


def test_ci_runs_both_shards_and_checks_their_coverage_together() -> None:
    flow = cast("dict[str, dict[str, dict[str, object]]]", yaml.safe_load(CI.read_text("utf-8")))
    tests, check = flow["jobs"]["tests"], flow["jobs"]["check"]
    matrix = cast("dict[str, list[str]]", cast("dict[str, object]", tests["strategy"])["matrix"])

    assert matrix["shard"] == ["1/2", "2/2"]
    assert matrix["python"] == ["3.14", "3.15"]
    assert check["needs"] == "tests"
    # A failed shard still gets its check, which fails on the missing coverage.
    assert check["if"] == "${{ !cancelled() }}"
    assert "just cov-combine origin/main 2 shards/*/.coverage" in str(check["steps"])
