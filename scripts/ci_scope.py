"""Which tests a pull request needs (decision-122): every test, or only those that read files.

Reads the changed paths, one per line, on standard input and prints ``all`` when one of them is
code, else ``files``. A file is no code when no unit test runs it: the tests that read such files
(tests/quality, the decisions and the tool reference, ``just test-files``) still run. Anything not
listed here is code, so a new kind of file runs every test until it is listed.
"""

import re
import sys
from typing import TYPE_CHECKING, TextIO

if TYPE_CHECKING:
    from collections.abc import Sequence

# Paths relative to the repository root. Not code: what only the live suite, the image build, the
# other workflows or a reader use. Code despite the folder: the vendored Paperless schema (adapter
# tests validate against it), the workflow that runs these tests and the tools it installs.
_CODE_INSIDE = re.compile(r"docs/vendor/.*|\.github/workflows/ci\.yml|\.github/tools/.*")
_NO_CODE_PATTERNS = (
    r"backlog/.*",
    r"docs/.*",
    r"[^/]+\.md",
    r"LICENSE",
    r"Dockerfile|\.dockerignore|\.trivyignore",
    r"tests/e2e/compose[^/]*\.yaml|tests/e2e/dovecot/.*",
    r"\.github/.*",
    r"server\.json|glama\.json",
    r"plugin/.*|\.claude-plugin/.*|\.cursor-plugin/.*|assets/.*",
)
_NO_CODE = re.compile("|".join(_NO_CODE_PATTERNS))


def is_code(path: str) -> bool:
    """Whether a change of this file can change what a unit test that does not read it sees."""
    return _CODE_INSIDE.fullmatch(path) is not None or _NO_CODE.fullmatch(path) is None


def split(tests: Sequence[tuple[str, str | None]], *, count: int) -> list[int]:
    """The shard 1..count of each test, given in collection order with its `xdist_group` or None.

    The ungrouped tests go round in turn, so every shard gets about as many of each module. A group
    (a costly module fixture, or tests that may not run beside each other) stays on one shard; the
    groups go round the shards by name (decision-124).
    """
    groups = sorted({group for _, group in tests if group is not None})
    pinned = {group: index % count + 1 for index, group in enumerate(groups)}
    shards: list[int] = []
    turn = 0
    for _, group in tests:
        if group is None:
            shards.append(turn % count + 1)
            turn += 1
        else:
            shards.append(pinned[group])
    return shards


def main(stdin: TextIO = sys.stdin, stdout: TextIO = sys.stdout) -> int:
    """Print the scope of the changed paths on stdin."""
    paths = [line.strip() for line in stdin if line.strip()]
    _ = stdout.write("all\n" if any(is_code(path) for path in paths) else "files\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
