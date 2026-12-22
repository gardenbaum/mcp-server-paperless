"""Every advisory the dependency audit skips stays one that does not apply (PLMCP-140).

An entry in .pip-audit-ignore is only allowed while the server does not use the affected part of
the package, so each one names the code it depends on and a test fails once that code is used.
"""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
IGNORE = ROOT / ".pip-audit-ignore"
SOURCES = sorted((ROOT / "src").rglob("*.py"))
# Advisories skipped by the audit, with the pattern of the code that would make each one apply.
NOT_USED = {
    # Pillow ImageMath integer division and modulo (GHSA-rr9w-vmjp-9cg9).
    "CVE-2026-137940": re.compile(r"\bImageMath\b"),
}


def ignored() -> list[str]:
    lines = IGNORE.read_text(encoding="utf-8").splitlines()
    return [line.strip() for line in lines if line.strip() and not line.startswith("#")]


def test_every_skipped_advisory_names_the_code_it_must_stay_away_from() -> None:
    assert sorted(ignored()) == sorted(NOT_USED)


def test_the_server_does_not_use_the_code_of_a_skipped_advisory() -> None:
    used = [
        f"{advisory}: {source.relative_to(ROOT)}"
        for advisory, pattern in NOT_USED.items()
        for source in SOURCES
        if pattern.search(source.read_text(encoding="utf-8"))
    ]

    assert used == []


def test_every_skipped_advisory_has_its_reason_link_and_date_above_it() -> None:
    lines = IGNORE.read_text(encoding="utf-8").splitlines()
    for advisory in ignored():
        comment = "\n".join(lines[: lines.index(advisory)]).rsplit("\n\n", 1)[-1]
        assert re.search(r"https://\S+", comment), advisory
        assert re.search(r"\b2\d{3}-\d{2}-\d{2}\b", comment), advisory
