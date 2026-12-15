"""Raise the release the plugin runs (decision-118): here, not in shell, to be tested.

The plugin in ``plugin/`` pins one release of this package, and its version is that release. After
a release the workflow ``plugin-pin.yml`` runs this script and opens the pull request.

Subcommands:

* ``version TAG``: print the release a tag names (``v1.2.3`` gives ``1.2.3``), or an empty line
  for a tag that is no plain release (a pre-release reaches no plugin user).
* ``raise VERSION``: write the version and the pin into both manifests, or into none.
"""

import argparse
import re
import sys
from pathlib import Path
from typing import TYPE_CHECKING, TextIO

if TYPE_CHECKING:
    from collections.abc import Sequence

MANIFESTS = ("plugin/.claude-plugin/plugin.json", "plugin/.cursor-plugin/plugin.json")
_PLAIN = r"\d+\.\d+\.\d+"
_TAG = re.compile(rf"v({_PLAIN})")
# The text is rewritten, not the parsed JSON: the diff of the pull request is these two values.
_VERSION = re.compile(rf'("version":\s*"){_PLAIN}(")')
_PIN = re.compile(rf"(mcp-server-paperless==){_PLAIN}()(?![\w.])")


class PinError(Exception):
    """The manifests cannot be raised; the message is for the person reading the job log."""


def release_of(tag: str) -> str:
    """The release a version tag names, empty for anything but ``vMAJOR.MINOR.PATCH``."""
    match = _TAG.fullmatch(tag)
    return match[1] if match else ""


def raise_pin(text: str, version: str) -> str:
    """The manifest with its version and its pin set to the release."""
    if not re.fullmatch(_PLAIN, version):
        message = f"not a plain release version: {version!r}"
        raise PinError(message)
    for pattern, what in ((_VERSION, "version"), (_PIN, "pin")):
        if len(pattern.findall(text)) != 1:
            message = f"expected exactly one {what} of the form 1.2.3"
            raise PinError(message)
        text = pattern.sub(rf"\g<1>{version}\g<2>", text)
    return text


class _Args(argparse.Namespace):
    command: str = ""
    value: str = ""


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Raise the release the plugin runs.")
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("version", "raise"):
        _ = commands.add_parser(name).add_argument("value")
    return parser


def main(argv: Sequence[str], *, root: Path, out: TextIO, err: TextIO) -> int:
    """Run one subcommand; returns the process exit code."""
    args = _parser().parse_args(argv, namespace=_Args())
    if args.command == "version":
        _ = out.write(f"{release_of(args.value)}\n")
        return 0
    raised: dict[str, str] = {}
    for name in MANIFESTS:
        try:
            raised[name] = raise_pin((root / name).read_text(encoding="utf-8"), args.value)
        except PinError as error:
            _ = err.write(f"{name}: {error}\n")
            return 1
    for name, text in raised.items():
        _ = (root / name).write_text(text, encoding="utf-8")
        _ = out.write(f"{name}: {args.value}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:], root=Path.cwd(), out=sys.stdout, err=sys.stderr))
