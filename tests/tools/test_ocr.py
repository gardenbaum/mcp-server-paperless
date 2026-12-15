"""The ocr toolset through the in-memory client on the seeded fake."""

from typing import cast

import pytest
from fakes.ocr import FakeOcrTemplate
from fakes.paperless import FakePaperless, FakeState, seeded
from fastmcp import Client
from harness import serve

from mcp_server_paperless.domain.ocr import OcrZone

pytestmark = [
    pytest.mark.anyio,
    pytest.mark.decision("decision-5"),
    pytest.mark.decision("decision-6"),
    pytest.mark.decision("decision-117"),
]

type Json = dict[str, object]

TOOLS = {
    "list_ocr_templates",
    "get_ocr_template",
    "create_ocr_template",
    "update_ocr_template",
    "delete_ocr_template",
    "test_ocr_zone",
    "run_zone_ocr",
}
ZONE: Json = {"name": "Vendor", "target": "title", "x": 0, "y": 0, "width": 100, "height": 20}


def state() -> FakeState:
    data = seeded()
    data.ocr.templates.append(
        FakeOcrTemplate(
            id=1,
            name="Invoices",
            owner=2,
            source_width=1000,
            source_height=1400,
            match="invoice",
            zones=[OcrZone(id=1, name="Top", target="title", x=0, y=0, width=100, height=50)],
        )
    )
    return data


def fake(data: FakeState | None = None) -> FakePaperless:
    return FakePaperless(data or state(), user="admin", allow_writes=True)


async def call(source: FakePaperless, tool: str, **arguments: object) -> Json:
    async with Client(serve(source, toolsets=["core", "ocr"])) as client:
        result = await client.call_tool(tool, arguments)
    assert result.structured_content is not None
    return result.structured_content


async def refusal(source: FakePaperless, tool: str, **arguments: object) -> str:
    async with Client(serve(source, toolsets=["core", "ocr"])) as client:
        result = await client.call_tool(tool, arguments, raise_on_error=False)
    assert result.is_error
    return str(result.content)


async def test_the_ocr_toolset_offers_seven_tools_and_read_only_mode_keeps_three() -> None:
    async with Client(serve(fake(), toolsets=["ocr"])) as client:
        names = {tool.name for tool in await client.list_tools()}
    async with Client(serve(fake(), toolsets=["ocr"], read_only=True)) as client:
        read_only = {tool.name for tool in await client.list_tools()}

    assert names == TOOLS
    assert read_only == {"list_ocr_templates", "get_ocr_template", "test_ocr_zone"}


async def test_the_default_profile_has_no_ocr_tool() -> None:
    async with Client(serve(fake())) as client:
        names = {tool.name for tool in await client.list_tools()}

    assert names.isdisjoint(TOOLS)


async def test_the_templates_are_listed() -> None:
    output = await call(fake(), "list_ocr_templates")

    assert output["count"] == 1
    [row] = cast("list[Json]", output["templates"])
    assert (row["name"], row["zones"], row["matching_algorithm"]) == ("Invoices", 1, "any")


async def test_a_template_is_read_by_name() -> None:
    output = await call(fake(), "get_ocr_template", template="Invoices")

    assert output["source_width"] == 1000
    [zone] = cast("list[Json]", output["zones"])
    assert (zone["name"], zone["target"]) == ("Top", "title")


async def test_a_template_is_created_and_updated() -> None:
    data = state()
    zone = {**ZONE, "name": "Sum", "target": "custom_field", "custom_field": "e2e-string"}

    made = await call(
        fake(data),
        "create_ocr_template",
        name="Bills",
        source_width=800,
        source_height=1000,
        zones=[ZONE, zone],
        match="bill",
        matching_algorithm="all",
        is_insensitive=False,
        sample_document=1,
        enabled=True,
        combine_formats={"title": "{Vendor}"},
    )
    changed = await call(
        fake(data),
        "update_ocr_template",
        template="Bills",
        name="Bills 2",
        source_width=900,
        source_height=1100,
        zones=[ZONE],
        match="b",
        matching_algorithm="regex",
        is_insensitive=True,
        sample_document=2,
        enabled=False,
        combine_formats={},
    )

    assert [z["custom_field_name"] for z in cast("list[Json]", made["zones"])] == [
        None,
        "e2e-string",
    ]
    assert (changed["name"], changed["enabled"], changed["source_width"]) == ("Bills 2", False, 900)
    assert len(cast("list[Json]", changed["zones"])) == 1


async def test_a_delete_needs_confirm() -> None:
    data = state()

    text = await refusal(fake(data), "delete_ocr_template", template="Invoices")
    deleted = await call(fake(data), "delete_ocr_template", template=1, confirm=True)

    assert "delete OCR template 'Invoices'" in text
    assert deleted["id"] == 1
    assert data.ocr.templates == []


async def test_a_zone_is_tested() -> None:
    data = state()
    data.ocr.zone_text[1] = "ACME"
    zone = {"x": 0, "y": 0, "width": 9, "height": 9, "page": 1, "validation_regex": "ACME"}

    output = await call(
        fake(data),
        "test_ocr_zone",
        document_id=1,
        zone=zone,
        source_width=1000,
        source_height=1400,
    )

    assert output == {"raw_text": "ACME", "value": "ACME", "regex": "ACME", "regex_match": True}


async def test_zone_ocr_needs_confirm_and_returns_the_task() -> None:
    data = state()

    text = await refusal(fake(data), "run_zone_ocr", document_ids=[1, 2], template="Invoices")
    output = await call(
        fake(data), "run_zone_ocr", document_ids=[1, 2], template="Invoices", confirm=True
    )

    assert "run zone OCR on documents 1, 2" in text
    assert output["outcome"] == "queued"
    assert output["task_id"]
    assert data.ocr.runs == [((1, 2), 1)]
