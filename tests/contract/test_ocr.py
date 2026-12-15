"""Contract of OcrReader and OcrWriter: the same assertions against the fake and a live Paperless.

Templates a test creates carry the scratch prefix (SCRATCH_TEMPLATE); the live backend deletes
them. They match no document (matching ``none``), so other tests never run them.
"""

import uuid
from typing import TYPE_CHECKING

import pytest

from contract.conftest import SCRATCH_TEMPLATE
from mcp_server_paperless.domain.errors import NotFound, PermissionDenied, Validation
from mcp_server_paperless.domain.ocr import OcrZone, TemplateValues

if TYPE_CHECKING:
    from contract.conftest import Backend, Ports
    from mcp_server_paperless.domain.ocr import OcrTemplate

pytestmark = [
    pytest.mark.anyio,
    pytest.mark.decision("decision-8"),
    pytest.mark.decision("decision-117"),
]

LIST, GET, TEST = (
    "OcrReader.list_ocr_templates",
    "OcrReader.get_ocr_template",
    "OcrReader.test_ocr_zone",
)
CREATE, UPDATE, DELETE, RUN = (
    "OcrWriter.create_ocr_template",
    "OcrWriter.update_ocr_template",
    "OcrWriter.delete_ocr_template",
    "OcrWriter.run_zone_ocr",
)
VIEWING = frozenset({"view_ocrtemplate", "view_document"})
ZONE = OcrZone(name="Top", target="title", x=0, y=0, width=400, height=100)


def scratch() -> str:
    return f"{SCRATCH_TEMPLATE}{uuid.uuid4().hex}"


async def made(ports: Ports, **values: object) -> OcrTemplate:
    settings: dict[str, object] = {
        "name": scratch(),
        "source_width": 1000,
        "source_height": 1400,
        "matching_algorithm": "none",
        "zones": (ZONE,),
    }
    return await ports.ocr_writes.create_ocr_template(
        TemplateValues.model_validate(settings | values)
    )


async def custom_field(ports: Ports, name: str) -> int:
    items = await ports.taxonomy.list_taxonomy("custom_field")
    return next(item.id for item in items if item.name == name)


@pytest.mark.contract(CREATE)
@pytest.mark.contract(GET)
async def test_a_created_template_keeps_its_settings_and_zones(backend: Backend) -> None:
    field = await custom_field(backend.admin, "e2e-string")
    zones = (
        ZONE,
        OcrZone(
            name="Number",
            custom_field=field,
            page=-1,
            x=10,
            y=20,
            width=300,
            height=40,
            ocr_language="deu+eng",
            transform="uppercase",
            validation_regex="[A-Z0-9]+",
            source_width=500,
            source_height=700,
        ),
    )

    template = await made(
        backend.admin,
        match="invoice",
        matching_algorithm="any",
        is_insensitive=False,
        enabled=False,
        zones=zones,
        combine_formats={"title": "{Top}"},
    )

    assert (template.match, template.matching_algorithm) == ("invoice", "any")
    assert (template.is_insensitive, template.enabled) == (False, False)
    assert template.combine_formats == {"title": "{Top}"}
    assert [z.model_copy(update={"id": None}) for z in template.zones] == list(zones)
    assert template.user_can_change is True
    assert await backend.admin.ocr.get_ocr_template(template.id) == template


@pytest.mark.contract(LIST)
async def test_the_templates_are_listed_by_name(backend: Backend) -> None:
    second = await made(backend.admin, name=f"{SCRATCH_TEMPLATE}z{uuid.uuid4().hex}")
    first = await made(backend.admin, name=f"{SCRATCH_TEMPLATE}a{uuid.uuid4().hex}")

    names = [t.name for t in await backend.admin.ocr.list_ocr_templates()]

    assert names.index(first.name) < names.index(second.name)


@pytest.mark.contract(LIST)
@pytest.mark.contract(GET)
async def test_a_user_without_the_view_permission_is_denied(backend: Backend) -> None:
    template = await made(backend.admin)

    for ports in (backend.reader, backend.blind):
        with pytest.raises(PermissionDenied):
            _ = await ports.ocr.list_ocr_templates()
        with pytest.raises(PermissionDenied):
            _ = await ports.ocr.get_ocr_template(template.id)


@pytest.mark.contract(GET)
async def test_a_missing_or_hidden_template_is_not_found(backend: Backend) -> None:
    template = await made(backend.admin)
    viewer = backend.restricted(VIEWING)

    with pytest.raises(NotFound, match="No OCR template 999999"):
        _ = await backend.admin.ocr.get_ocr_template(999_999)
    with pytest.raises(NotFound, match=f"No OCR template {template.id}"):
        _ = await viewer.ocr.get_ocr_template(template.id)
    assert template.id not in {t.id for t in await viewer.ocr.list_ocr_templates()}


@pytest.mark.contract(CREATE)
async def test_a_template_paperless_rejects_is_a_validation_error(backend: Backend) -> None:
    wide = OcrZone(name="Wide", target="title", x=900, y=0, width=200, height=10)
    twice = (ZONE, ZONE)
    titled = OcrZone(name="T", target="title", custom_field=1, x=0, y=0, width=10, height=10)

    for zones in ((wide,), twice, (titled,)):
        with pytest.raises(Validation):
            _ = await made(backend.admin, zones=zones)


@pytest.mark.contract(CREATE)
async def test_a_user_without_the_add_permission_is_denied(backend: Backend) -> None:
    with pytest.raises(PermissionDenied):
        _ = await made(backend.restricted(VIEWING))


@pytest.mark.contract(UPDATE)
async def test_an_update_changes_what_it_names_and_zones_replace_all(backend: Backend) -> None:
    template = await made(backend.admin, match="old")
    zone = OcrZone(name="Other", target="asn", x=1, y=2, width=30, height=40, transform="numeric")

    changed = await backend.admin.ocr_writes.update_ocr_template(
        template.id, TemplateValues(enabled=False, zones=(zone,))
    )

    assert (changed.name, changed.match, changed.enabled) == (template.name, "old", False)
    assert [z.model_copy(update={"id": None}) for z in changed.zones] == [zone]


@pytest.mark.contract(UPDATE)
async def test_an_update_of_a_missing_template_is_not_found(backend: Backend) -> None:
    with pytest.raises(NotFound, match="No OCR template 999999"):
        _ = await backend.admin.ocr_writes.update_ocr_template(
            999_999, TemplateValues(enabled=False)
        )


@pytest.mark.contract(DELETE)
async def test_a_deleted_template_is_gone_and_a_second_delete_is_not_found(
    backend: Backend,
) -> None:
    template = await made(backend.admin)

    await backend.admin.ocr_writes.delete_ocr_template(template.id)

    with pytest.raises(NotFound):
        _ = await backend.admin.ocr.get_ocr_template(template.id)
    with pytest.raises(NotFound):
        await backend.admin.ocr_writes.delete_ocr_template(template.id)


@pytest.mark.contract(DELETE)
async def test_a_user_without_the_delete_permission_is_denied(backend: Backend) -> None:
    template = await made(backend.admin)

    with pytest.raises((PermissionDenied, NotFound)):
        await backend.restricted(VIEWING).ocr_writes.delete_ocr_template(template.id)
    assert await backend.admin.ocr.get_ocr_template(template.id) == template


@pytest.mark.contract(TEST)
async def test_a_tested_zone_changes_nothing_and_checks_no_regex_it_lacks(
    backend: Backend,
) -> None:
    document = backend.new_pdf(1)
    before = await backend.admin.documents.get_document(document)
    zone = ZONE.model_copy(update={"source_width": 1000, "source_height": 1400})

    tested = await backend.admin.ocr.test_ocr_zone(document, zone)

    assert (tested.regex, tested.regex_match) == ("", None)
    assert await backend.admin.documents.get_document(document) == before


@pytest.mark.contract(TEST)
async def test_a_zone_on_an_unknown_document_is_rejected(backend: Backend) -> None:
    zone = ZONE.model_copy(update={"source_width": 1000, "source_height": 1400})

    with pytest.raises(Validation):
        _ = await backend.admin.ocr.test_ocr_zone(999_999, zone)
    with pytest.raises(PermissionDenied):
        _ = await backend.reader.ocr.test_ocr_zone(1, zone)


@pytest.mark.contract(RUN)
async def test_zone_ocr_with_a_template_is_queued_and_without_one_skipped(
    backend: Backend,
) -> None:
    template = await made(backend.admin)
    document = backend.new_document()

    queued = await backend.admin.ocr_writes.run_zone_ocr([document], template.id)
    skipped = await backend.admin.ocr_writes.run_zone_ocr([document], None)

    assert queued.task_id
    assert not queued.skipped
    assert (skipped.task_id, skipped.skipped) == (None, True)


@pytest.mark.contract(RUN)
async def test_zone_ocr_on_several_documents_queues_one_task(backend: Backend) -> None:
    template = await made(backend.admin)
    documents = backend.new_documents(2)

    started = await backend.admin.ocr_writes.run_zone_ocr(documents, template.id)

    assert started.task_id
    assert not started.skipped


@pytest.mark.contract(RUN)
async def test_zone_ocr_is_refused_for_what_cannot_run(backend: Backend) -> None:
    document = backend.new_document()
    writes = backend.admin.ocr_writes

    with pytest.raises(NotFound):
        _ = await writes.run_zone_ocr([999_999], None)
    with pytest.raises(Validation):
        _ = await writes.run_zone_ocr([document, 999_999], None)
    with pytest.raises(Validation):
        _ = await writes.run_zone_ocr([document], 999_999)
    with pytest.raises(PermissionDenied):
        _ = await backend.reader.ocr_writes.run_zone_ocr([document], None)
