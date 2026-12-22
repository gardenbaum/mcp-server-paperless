"""The README and the pages in docs/ say what the code does (PLMCP-51).

Numbers and names in the documentation are checked against the catalogue and the settings, and
every relative link must lead somewhere, so the landing page cannot go stale unnoticed. The tool
reference itself (docs/tools.md) is generated; tests/tools/test_tools_doc.py keeps it current.
"""

import re
from pathlib import Path
from typing import TYPE_CHECKING

import pytest

from mcp_server_paperless.settings import (
    HttpSettings,
    OidcSettings,
    PaperlessSettings,
    ServerSettings,
)
from mcp_server_paperless.tools._shared import LOCAL_TOOLSETS, TOOL_TOOLSETS, TOOLSETS

if TYPE_CHECKING:
    from pydantic_settings import BaseSettings

ROOT = Path(__file__).resolve().parents[2]
README = ROOT / "README.md"
DOCS = ROOT / "docs"
PRIVACY = ROOT / "PRIVACY.md"
SECURITY = ROOT / "SECURITY.md"
ADVISORY = "https://github.com/gardenbaum/mcp-server-paperless/security/advisories/new"
# The pages written for users; the reading guides for contributors are checked for links too.
# llms.txt is the same overview for AI assistants and search (PLMCP-139).
LLMS = ROOT / "llms.txt"
PAGES = (
    README,
    PRIVACY,
    SECURITY,
    LLMS,
    ROOT / "plugin" / "README.md",
    *sorted(DOCS.glob("*.md")),
)
NAMES = [page.relative_to(ROOT).as_posix() for page in PAGES]
# Every current doc and the Dockerfile; decisions and tasks keep the names of their time.
NAMED = (
    *sorted(ROOT.glob("*.md")),
    LLMS,
    ROOT / "plugin" / "README.md",
    *sorted(DOCS.glob("*.md")),
    *sorted((ROOT / "backlog" / "docs").rglob("*.md")),
    ROOT / "Dockerfile",
)
# The defaults of the server settings, without reading the environment.
DEFAULT_TOOLSETS = ServerSettings.model_construct().toolsets

SIZE = re.compile(r"\b(\d+) tools in (\d+) toolsets\b")
DEFAULT_SIZE = re.compile(r"\b(\d+) tools by default\b")
# A row of the README's toolset overview: | `core` | 16 | ...
TOOLSET_ROW = re.compile(r"^\| `([a-z]+)` \| (\d+) \|", re.MULTILINE)
LINK = re.compile(r"\[[^\]]*\]\(([^)\s]+)\)")
HEADING = re.compile(r"^#{1,6}\s+(.*?)\s*$", re.MULTILINE)
FENCE = re.compile(r"^```.*?^```", re.MULTILINE | re.DOTALL)
# PyPI renders the README on its own page, where a relative link leads nowhere, so the README
# links files of the repository by their URL on main; they are checked like relative links.
BLOB = "https://github.com/gardenbaum/mcp-server-paperless/blob/main/"
# Images are embedded by their raw URL on main, for the same reason.
RAW = "https://raw.githubusercontent.com/gardenbaum/mcp-server-paperless/main/"
DEMO = DOCS / "demo" / "demo.gif"
DEMO_IMAGE = re.compile(rf"!\[([^\]]*)\]\({re.escape(RAW)}docs/demo/demo\.gif\)")
# The repository and image names before the rename to mcp-server-paperless (PLMCP-59), whatever
# the host or scheme (web, SSH, API, raw, badge, image), also URL-encoded inside a badge's query.
OLD_NAMES = re.compile(
    r"gardenbaum(?:/|%2F)(?:packages/container/(?:package/)?)?paperless-mcp(?!\w)", re.IGNORECASE
)


# The tools of every mode: one exists only over stdio with upload directories.
ALL_TOOLS = {**TOOL_TOOLSETS, **LOCAL_TOOLSETS}


def prose(page: Path) -> str:
    """The page without its code blocks, where a `#` starts a comment and `](` is no link."""
    return FENCE.sub("", page.read_text(encoding="utf-8"))


def anchor(heading: str) -> str:
    """The anchor GitHub gives a heading: lower case, punctuation dropped, spaces to hyphens."""
    text = re.sub(r"[`*_]|\[([^\]]*)\]\([^)]*\)", r"\1", heading).lower()
    return re.sub(r"\s", "-", re.sub(r"[^\w\s-]", "", text))


def anchors(page: Path) -> set[str]:
    return {anchor(found[1]) for found in HEADING.finditer(prose(page))}


def test_the_anchor_of_a_heading_is_the_one_github_makes() -> None:
    assert anchor("Run over HTTP") == "run-over-http"
    assert anchor("`core` (on by default)") == "core-on-by-default"
    assert anchor("Optional: sign in (claude.ai)") == "optional-sign-in-claudeai"


@pytest.mark.parametrize("page", PAGES, ids=NAMES)
def test_the_stated_size_of_the_catalogue_is_the_real_one(page: Path) -> None:
    for found in SIZE.finditer(prose(page)):
        assert (int(found[1]), int(found[2])) == (len(ALL_TOOLS), len(TOOLSETS))


def test_the_readme_states_the_size_of_the_catalogue_and_of_the_default_profile() -> None:
    text = prose(README)
    default = [tool for tool, toolset in TOOL_TOOLSETS.items() if toolset in DEFAULT_TOOLSETS]

    assert SIZE.search(text), "the README no longer says how many tools there are"
    stated = {int(found[1]) for found in DEFAULT_SIZE.finditer(text)}
    assert stated, "the README no longer says how many tools are on by default"
    assert stated == {len(default)}


def test_the_readme_overview_has_every_toolset_with_its_number_of_tools() -> None:
    rows = {found[1]: int(found[2]) for found in TOOLSET_ROW.finditer(prose(README))}
    sizes = dict.fromkeys(TOOLSETS, 0)
    for toolset in ALL_TOOLS.values():
        sizes[toolset] += 1

    assert rows == sizes


def test_the_toolsets_page_has_a_section_for_every_toolset() -> None:
    sections = anchors(DOCS / "configuration.md")

    assert [name for name in sorted(TOOLSETS) if name not in sections] == []


@pytest.mark.parametrize(
    "settings", [PaperlessSettings, ServerSettings, HttpSettings, OidcSettings]
)
def test_every_setting_is_documented(settings: type[BaseSettings]) -> None:
    documented = "".join(prose(page) for page in DOCS.glob("*.md"))
    prefix = settings.model_config.get("env_prefix") or ""
    variables = [f"{prefix}{field}".upper() for field in settings.model_fields]

    assert [name for name in variables if f"`{name}`" not in documented] == []


@pytest.mark.parametrize("page", PAGES, ids=NAMES)
def test_every_relative_link_leads_to_a_file_and_a_heading(page: Path) -> None:
    broken: list[str] = []
    for found in LINK.finditer(prose(page)):
        link = found[1]
        in_repository = link.startswith((BLOB, RAW))
        if not in_repository and re.match(r"[a-z][a-z0-9+.-]*:", link):
            continue  # an absolute URL (https:, mailto:)
        path, _, fragment = link.removeprefix(BLOB).removeprefix(RAW).partition("#")
        base = ROOT if in_repository else page.parent
        target = (base / path).resolve() if path else page
        missing_heading = fragment and target.suffix == ".md" and fragment not in anchors(target)
        if not target.exists() or missing_heading:
            broken.append(link)

    assert broken == []


def gif_seconds(data: bytes) -> float:
    """How long one run of a GIF takes: the sum of its frame delays."""

    def colour_table(flags: int) -> int:
        return 3 << ((flags & 7) + 1) if flags & 0x80 else 0

    def after_sub_blocks(at: int) -> int:
        while data[at]:
            at += data[at] + 1
        return at + 1

    assert data[:6] == b"GIF89a"
    at, hundredths = 13 + colour_table(data[10]), 0
    while data[at] != 0x3B:  # the trailer
        if data[at] == 0x21:  # an extension; 0xF9 is the graphic control with the frame's delay
            if data[at + 1] == 0xF9:
                hundredths += int.from_bytes(data[at + 4 : at + 6], "little")
            at = after_sub_blocks(at + 2)
        else:  # an image: descriptor, optional colour table, code size, data
            assert data[at] == 0x2C
            at = after_sub_blocks(at + 11 + colour_table(data[at + 9]))
    return hundredths / 100


def test_the_duration_of_a_gif_is_the_sum_of_its_frame_delays() -> None:
    def frame(delay: int, flags: int = 0, colours: bytes = b"") -> bytes:
        control = b"\x21\xf9\x04\x00" + delay.to_bytes(2, "little") + b"\x00\x00"
        image = b"\x2c" + bytes(8) + bytes([flags]) + colours + b"\x02\x02\x4c\x01\x00"
        return control + image

    head = b"GIF89a" + b"\x01\x00\x01\x00\x80\x00\x00" + bytes(6)
    loop = b"\x21\xff\x0bNETSCAPE2.0\x03\x01\x00\x00\x00"

    # The second frame has a local colour table, full of trailer bytes to trip a naive parser.
    assert gif_seconds(head + loop + frame(150) + frame(100, 0x80, b"\x3b" * 6) + b"\x3b") == 2.5


def demo_texts() -> tuple[str, str]:
    """The alt text of the demo and the caption under it, at the top of the README."""
    top = prose(README).partition("\n## ")[0]
    found = DEMO_IMAGE.search(top)
    assert found, "the README shows no demo before its first section"
    caption = re.match(r"\s*<sub>(.*?)</sub>", top[found.end() :], re.DOTALL)
    assert caption, "no caption under the demo"
    return found[1], caption[1]


@pytest.mark.parametrize("word", ["scripted", "invented", "shortened"])
def test_the_demo_says_what_is_scripted_invented_and_shortened(word: str) -> None:
    alt, caption = demo_texts()

    assert re.search(rf"\b{word}\b", alt), "the alt text does not say it"
    assert re.search(rf"\b{word}\b", caption), "the caption does not say it"
    assert re.search(rf"\b{word}\b.*RESET", demo_header()), "the header in the GIF does not say it"


def demo_header() -> str:
    """The lines of the demo script that print the header of every scene."""
    script = (DOCS / "demo" / "demo.py").read_text(encoding="utf-8")
    return script.partition("def scene(")[2].partition("\ndef ")[0]


def test_the_demo_names_the_versions_it_is_recorded_with() -> None:
    """The caption names the recorded Paperless, which may be older than that of the live tests."""
    script = (DOCS / "demo" / "demo.py").read_text(encoding="utf-8")
    server = re.search(r'^SERVER = "mcp-server-paperless==([\d.]+)"$', script, re.MULTILINE)
    assert server

    _, caption = demo_texts()
    version = re.escape(server[1])
    assert re.search(rf"Version {version} against a real paperless-ngx 3\.\d+\.\d+ ", caption)
    # The scenes ask the server, so the recording cannot name another release than it ran.
    assert not re.search(r"paperless-ngx \d", script)
    assert not re.search(r"\b3\.\d+\.\d+\b", script.replace(server[0], ""))


def test_the_demo_is_short_and_loads_quickly() -> None:
    data = DEMO.read_bytes()

    assert len(data) <= 500_000  # the large-file hook stops a larger one
    assert 0 < gif_seconds(data) <= 30


def test_the_demo_recipe_only_ever_touches_its_own_compose_project() -> None:
    """It deletes volumes: COMPOSE_PROJECT_NAME must not point it at the live-test stack."""
    justfile = (ROOT / "justfile").read_text(encoding="utf-8")
    recipe = justfile.partition("\ndemo:\n")[2].partition("\n\n")[0]
    commands = [line.strip() for line in recipe.splitlines() if "docker" in line]
    uses = re.findall(r'"\$\{compose\[@\]\}" (\w+)', recipe)

    assert commands == [
        (
            "compose=(docker compose -p mcp-server-paperless-demo -f docs/demo/compose.yaml "
            "--profile record)"
        )
    ]
    assert uses == ["down", "down", "run"], "trap, a clean start, the recording"


def test_a_failed_recording_leaves_the_committed_demo_alone() -> None:
    tape = (DOCS / "demo" / "demo.tape").read_text(encoding="utf-8")
    dockerfile = (DOCS / "demo" / "Dockerfile").read_text(encoding="utf-8")

    assert re.findall(r"^Output (.*)$", tape, re.MULTILINE) == ["new.gif"]
    assert "test -e played && cp new.gif /out/demo.gif" in dockerfile


def test_the_demo_resolves_its_packages_as_of_a_fixed_day() -> None:
    dockerfile = (DOCS / "demo" / "Dockerfile").read_text(encoding="utf-8")
    script = (DOCS / "demo" / "demo.py").read_text(encoding="utf-8")

    assert re.search(r"^ENV UV_EXCLUDE_NEWER=\d{4}-\d\d-\d\dT", dockerfile, re.MULTILINE)
    # The server's process gets only the environment it is given.
    assert '"UV_EXCLUDE_NEWER": os.environ["UV_EXCLUDE_NEWER"]' in script


def test_the_readme_links_every_page_written_for_users() -> None:
    text = prose(README)
    guides = {"fastmcp-reading-guide.md", "paperless-reading-guide.md"}
    pages = sorted(page.name for page in DOCS.glob("*.md") if page.name not in guides)

    assert pages, "docs/ holds no page for users"
    assert [name for name in pages if f"({BLOB}docs/{name}" not in text] == []


def test_the_readme_has_a_privacy_section_that_links_the_policy() -> None:
    # Anthropic asks local connectors for a "Privacy Policy" section in the README (PLMCP-71).
    _, heading, rest = prose(README).partition("\n## Privacy Policy\n")

    assert heading
    assert f"({BLOB}PRIVACY.md)" in rest.partition("\n## ")[0]


@pytest.mark.parametrize(
    "name", ["configuration.md", "http.md", "claude-ai-connector.md", "container.md"]
)
def test_the_pages_on_running_the_server_link_the_privacy_policy(name: str) -> None:
    assert "../PRIVACY.md" in {
        found[1].partition("#")[0] for found in LINK.finditer(prose(DOCS / name))
    }


def test_the_privacy_policy_covers_what_the_directory_asks_for() -> None:
    # Collection, use and storage, third-party sharing, retention and contact.
    assert {
        "what-the-server-reads-and-writes",
        "what-the-server-stores",
        "what-the-server-logs",
        "what-your-client-and-installer-store",
        "where-your-data-goes",
        "how-long-data-is-kept",
        "contact",
    } <= anchors(PRIVACY)


@pytest.mark.parametrize("page", [README, PRIVACY, SECURITY], ids=["readme", "privacy", "security"])
def test_security_problems_have_a_private_contact(page: Path) -> None:
    assert ADVISORY in page.read_text(encoding="utf-8")


def test_the_privacy_policy_is_dated_and_fits_the_line_length() -> None:
    text = PRIVACY.read_text(encoding="utf-8")

    assert re.search(r"^Effective \d{4}-\d{2}-\d{2}\.", text, re.MULTILINE)
    assert [line for line in text.splitlines() if len(line) > 100] == []


@pytest.mark.parametrize(
    "name",
    [
        "https://github.com/gardenbaum/paperless-mcp",
        "https://github.com/gardenbaum/paperless-mcp/actions",
        "ghcr.io/gardenbaum/paperless-mcp:0.2.0",
        "https://img.shields.io/github/v/release/gardenbaum/paperless-mcp?logo=github",
        "https://img.shields.io/badge/dynamic/json?url=https%3A%2F%2Fapi.github.com%2Frepos%2Fgardenbaum%2Fpaperless-mcp",
        "https://raw.githubusercontent.com/gardenbaum/paperless-mcp/main/README.md",
        "git@github.com:gardenbaum/paperless-mcp.git",
        "ssh://git@github.com/gardenbaum/paperless-mcp.git",
        "https://api.github.com/repos/gardenbaum/paperless-mcp/pulls",
        "gh api -X PUT repos/gardenbaum/paperless-mcp/pulls/{n}/merge",
        "https://github.com/users/gardenbaum/packages/container/package/paperless-mcp",
        "https://api.github.com/users/gardenbaum/packages/container/paperless-mcp",
        "gh pr list -R Gardenbaum/Paperless-MCP",
    ],
)
def test_the_guard_finds_the_old_name_in_every_form(name: str) -> None:
    assert OLD_NAMES.search(name)


@pytest.mark.parametrize(
    "name",
    [
        "https://github.com/gardenbaum/mcp-server-paperless",
        "git@github.com:gardenbaum/mcp-server-paperless.git",
        "ghcr.io/gardenbaum/mcp-server-paperless:0.3.0",
        "https://pypi.org/project/paperless-mcp/",  # an unrelated project the docs warn about
        "https://github.com/baruchiro/paperless-mcp",
        "`paperless-mcp` and `paperless-mcp-http`",  # the old command names still work
        "backlog/docs/doc-1 - paperless-mcp-design.md",
        "/var/lib/paperless-mcp",
    ],
)
def test_the_guard_leaves_other_projects_and_the_old_command_names_alone(name: str) -> None:
    assert not OLD_NAMES.search(name)


def test_the_guard_covers_the_design_the_workflow_guide_and_the_dockerfile() -> None:
    names = [path.name for path in NAMED]

    assert {
        "README.md",
        "PRIVACY.md",
        "SECURITY.md",
        "CLAUDE.md",
        "AGENTS.md",
        "http.md",
        "Dockerfile",
    } <= set(names)
    assert [name for name in names if name.startswith(("doc-1 ", "doc-2 "))] == [
        "doc-1 - paperless-mcp-design.md",
        "doc-2 - AI-contributor-workflow.md",
    ]


@pytest.mark.decision("decision-37")
@pytest.mark.parametrize("page", NAMED, ids=[page.relative_to(ROOT).as_posix() for page in NAMED])
def test_no_page_uses_the_old_repository_name(page: Path) -> None:
    lines = page.read_text(encoding="utf-8").splitlines()
    stale = [line for line in lines if OLD_NAMES.search(line)]

    assert stale == []


def test_the_readme_links_files_by_url_so_they_work_on_the_pypi_page() -> None:
    links = [found[1] for found in LINK.finditer(prose(README))]

    assert [link for link in links if not re.match(r"[a-z][a-z0-9+.-]*:|#", link)] == []


@pytest.mark.decision("decision-97")
@pytest.mark.parametrize("page", ["README.md", "docs/configuration.md", "docs/container.md"])
def test_the_pages_that_name_the_selection_say_how_a_toolset_is_only_read(page: str) -> None:
    assert "`name:read`" in prose(ROOT / page)


# The listing of the server on Glama, which glama.json claims for its maintainer (PLMCP-139).
GLAMA = "https://glama.ai/mcp/servers/gardenbaum/mcp-server-paperless"
FAQ = "Frequently asked questions"
# A link of llms.txt: - [name](https://...): notes
LLMS_ITEM = re.compile(r"- \[[^\]]+\]\(https://[^)\s]+\)(: .+)?$")
COMPARISON_ROW = re.compile(r"^\| \*\*mcp-server-paperless\*\* \| (\d+) / (\d+) \|", re.MULTILINE)


def section(page: Path, heading: str) -> str:
    """The text of a second-level section of a page, up to the next one."""
    pattern = rf"^## {re.escape(heading)}\n(.*?)(?=^## |\Z)"
    found = re.search(pattern, prose(page), re.MULTILINE | re.DOTALL)
    assert found, f"{page.name} has no section {heading!r}"
    return found[1]


def test_the_readme_links_the_glama_listing_with_its_score_badge() -> None:
    """The awesome-mcp-servers list takes entries sooner whose README links their listing."""
    top = prose(README).split("\n## ", 1)[0]

    assert f"[![Glama score]({GLAMA}/badges/score.svg)]({GLAMA})" in top


def test_the_comparison_states_the_real_size_of_the_default_profile_and_the_catalogue() -> None:
    found = COMPARISON_ROW.search(prose(README))
    default = [tool for tool, toolset in TOOL_TOOLSETS.items() if toolset in DEFAULT_TOOLSETS]

    assert found, "the comparison has no row for this server"
    assert (int(found[1]), int(found[2])) == (len(default), len(ALL_TOOLS))


def test_the_readme_answers_the_questions_users_ask_an_assistant() -> None:
    """Each question is its own heading, so an answer can be linked and quoted on its own."""
    questions = [
        found[1] for found in re.finditer(r"^### (.+)$", section(README, FAQ), re.MULTILINE)
    ]

    assert len(questions) >= 8
    assert [question for question in questions if not question.endswith("?")] == []
    assert any("paperless-ngx" in question for question in questions)


def test_the_readme_lists_the_faq_in_its_navigation() -> None:
    top = prose(README).split("\n## ", 1)[0]

    assert f"[FAQ](#{anchor(FAQ)})" in top


def test_llms_txt_follows_the_format_of_llmstxt_org() -> None:
    """A title, a one-paragraph summary as a quote, then sections of links with notes."""
    lines = LLMS.read_text(encoding="utf-8").splitlines()
    sections = [line for line in lines if line.startswith("## ")]
    items = [line for line in lines if line.startswith("- ")]

    assert lines[0] == "# mcp-server-paperless"
    assert lines[2].startswith("> ")
    assert [line for line in lines[1:] if line.startswith("# ")] == []
    assert sections
    assert items
    assert [item for item in items if not LLMS_ITEM.match(item)] == []


def test_llms_txt_links_every_page_the_readme_links_for_users() -> None:
    text = LLMS.read_text(encoding="utf-8")
    link = rf"\({re.escape(BLOB)}((?:docs/)?[A-Z]*[a-z-]*\.md)\)"
    pages = {found[1] for found in re.finditer(link, prose(README))}

    assert pages
    assert [page for page in sorted(pages) if f"({BLOB}{page})" not in text] == []
