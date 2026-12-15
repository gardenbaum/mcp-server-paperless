"""The ocr toolset through the assembled server against the seeded paperless-ngx 3.6.1 stack.

The templates this module makes match no document and their zones write nowhere (a custom field
target without a field), so the seeded documents keep their values.
"""

import uuid
from typing import TYPE_CHECKING, cast

import pytest
from fastmcp import Client
from harness import paperless_settings, server_settings

from e2e.helpers import results
from mcp_server_paperless.server import create_server

if TYPE_CHECKING:
    from collections.abc import AsyncIterator

    from fastmcp.client.transports import FastMCPTransport

    from e2e.helpers import Stack

pytestmark = [pytest.mark.e2e, pytest.mark.anyio, pytest.mark.decision("decision-117")]

type Json = dict[str, object]
type Connected = Client[FastMCPTransport]

PUBLIC = "e2e-public-invoice"
# Templates this module creates; the contract suite's cleanup removes leftovers of a crashed run.
SCRATCH = "contract-ocr-e2e-"
# A zone over the whole page, measured on an image of the same size.
SIZE = 1000
WHOLE: Json = {"x": 0, "y": 0, "width": SIZE, "height": SIZE}


@pytest.fixture
async def client(stack: Stack) -> AsyncIterator[Connected]:
    server = create_server(
        paperless_settings(stack.base_url, stack.admin_token),
        server_settings(toolsets=["core", "ocr"]),
    )
    async with Client(server) as connected:
        yield connected
    for template in results(stack.admin.get("/api/ocr_templates/", params={"page_size": 100})):
        if str(template["name"]).startswith(SCRATCH):
            _ = stack.admin.delete(f"/api/ocr_templates/{template['id']}/")


async def call(client: Connected, tool: str, **arguments: object) -> Json:
    result = await client.call_tool(tool, arguments)
    assert result.structured_content is not None
    return result.structured_content


async def public_id(client: Connected) -> int:
    found = await call(client, "search_documents", title_contains=PUBLIC, page_size=1)
    [row] = cast("list[Json]", found["documents"])
    return cast("int", row["id"])


async def test_a_zone_over_the_page_reads_its_text(client: Connected) -> None:
    document = await public_id(client)

    tested = await call(
        client,
        "test_ocr_zone",
        document_id=document,
        zone={**WHOLE, "transform": "uppercase", "validation_regex": ".*ACME.*"},
        source_width=SIZE,
        source_height=SIZE,
    )

    assert "ACME" in str(tested["value"])
    assert tested["regex_match"] is True


async def test_a_template_is_created_changed_run_and_deleted_by_name(client: Connected) -> None:
    name = f"{SCRATCH}{uuid.uuid4().hex[:8]}"
    document = await public_id(client)
    zone: Json = {"name": "Page", "target": "custom_field", **WHOLE}

    made = await call(
        client,
        "create_ocr_template",
        name=name,
        source_width=SIZE,
        source_height=SIZE,
        zones=[zone],
        matching_algorithm="none",
    )
    changed = await call(client, "update_ocr_template", template=name, enabled=False)
    listed = await call(client, "list_ocr_templates")
    run = await call(client, "run_zone_ocr", document_ids=[document], template=name, confirm=True)
    task = await call(client, "get_task", task_id=run["task_id"], wait_seconds=60)
    deleted = await call(client, "delete_ocr_template", template=name, confirm=True)

    assert [z["name"] for z in cast("list[Json]", made["zones"])] == ["Page"]
    assert changed["enabled"] is False
    assert name in {str(t["name"]) for t in cast("list[Json]", listed["templates"])}
    assert run["outcome"] == "queued"
    assert task["state"] == "success"
    assert deleted["name"] == name


async def test_zone_ocr_without_a_matching_template_is_skipped(client: Connected) -> None:
    document = await public_id(client)

    run = await call(client, "run_zone_ocr", document_ids=[document], confirm=True)

    assert (run["outcome"], run["task_id"]) == ("skipped", None)
