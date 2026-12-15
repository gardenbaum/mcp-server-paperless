"""OcrService: templates by name or id, custom fields by name, confirmation, zone OCR."""

from typing import TYPE_CHECKING, final, override

import pytest
from fakes.accounts import ADMIN
from fakes.ocr import FakeOcrTemplate
from fakes.paperless import FakePaperless, FakeState, FakeUser, seeded

from mcp_server_paperless.domain.errors import (
    Ambiguous,
    ConfirmationRequired,
    NotFound,
    PermissionDenied,
    UpstreamUnavailable,
    Validation,
)
from mcp_server_paperless.domain.ocr import OcrZone, TemplateSpec, ZoneInput, ZoneShape
from mcp_server_paperless.paperless.auth import StaticTokenProvider
from mcp_server_paperless.services.ocr import OcrService
from mcp_server_paperless.services.taxonomy import TaxonomyResolver

if TYPE_CHECKING:
    from mcp_server_paperless.domain.ocr import OcrTemplate, TemplateMatching
    from mcp_server_paperless.domain.taxonomy import TaxonomyItem, TaxonomyKind

pytestmark = [
    pytest.mark.anyio,
    pytest.mark.decision("decision-5"),
    pytest.mark.decision("decision-6"),
]

ZONE = OcrZone(id=1, name="Top", target="title", x=0, y=0, width=100, height=50)


def state(*templates: FakeOcrTemplate) -> FakeState:
    data = seeded()
    data.ocr.templates.extend(templates)
    return data


def template(  # noqa: PLR0913 -- what the tests vary
    number: int,
    name: str,
    *,
    owner: int | None = 2,
    zones: list[OcrZone] | None = None,
    match: str = "",
    matching_algorithm: TemplateMatching = "any",
) -> FakeOcrTemplate:
    return FakeOcrTemplate(
        id=number,
        name=name,
        owner=owner,
        source_width=1000,
        source_height=1400,
        zones=[ZONE] if zones is None else zones,
        match=match,
        matching_algorithm=matching_algorithm,
    )


def service(data: FakeState, user: str = ADMIN[0]) -> tuple[FakePaperless, OcrService]:
    fake = FakePaperless(data, user=user, allow_writes=True)
    resolver = TaxonomyResolver(fake, StaticTokenProvider("t"), ttl=3600.0)
    return fake, OcrService(fake, fake, resolver)


async def test_the_list_counts_zones_and_says_who_may_change() -> None:
    data = state(template(1, "Invoices"), template(2, "Bills", zones=[]))
    _, ocr = service(data)

    listing = await ocr.list()

    assert listing.count == 2
    assert [(t.name, t.zones, t.can_change) for t in listing.templates] == [
        ("Bills", 0, True),
        ("Invoices", 1, True),
    ]


async def test_a_template_is_found_by_name_and_shows_the_names_of_its_fields() -> None:
    field_zone = OcrZone(id=2, name="Sum", custom_field=1, x=0, y=0, width=10, height=10)
    _, ocr = service(state(template(1, "Invoices", zones=[ZONE, field_zone])))

    shown = await ocr.get("invoices")

    assert shown.id == 1
    assert [(z.name, z.custom_field_name) for z in shown.zones] == [
        ("Top", None),
        ("Sum", "e2e-string"),
    ]


async def test_an_unknown_template_points_at_the_list() -> None:
    _, ocr = service(state(template(1, "Invoices")))

    with pytest.raises(NotFound) as raised:
        _ = await ocr.get("Receipts")

    assert "list_ocr_templates" in (raised.value.hint or "")


async def test_a_name_two_templates_share_is_ambiguous() -> None:
    _, ocr = service(state(template(1, "Invoices"), template(2, "Invoices", owner=None)))

    with pytest.raises(Ambiguous):
        _ = await ocr.get("Invoices")


@final
class NoFields(FakePaperless):
    """A fake whose custom fields cannot be read."""

    @override
    async def list_taxonomy(self, kind: TaxonomyKind) -> list[TaxonomyItem]:
        if kind == "custom_field":
            message = "down"
            raise UpstreamUnavailable(message)
        return await super().list_taxonomy(kind)


async def test_a_template_is_shown_also_when_its_field_names_cannot_be_read() -> None:
    field_zone = OcrZone(id=2, name="Sum", custom_field=1, x=0, y=0, width=10, height=10)
    fake = NoFields(state(template(1, "Invoices", zones=[field_zone])), user=ADMIN[0])
    ocr = OcrService(fake, fake, TaxonomyResolver(fake, StaticTokenProvider("t"), ttl=1.0))

    shown = await ocr.get(1)

    assert shown.zones[0].custom_field_name is None


async def test_a_template_is_created_with_custom_fields_by_name() -> None:
    data = state()
    _, ocr = service(data)
    zones = (
        ZoneInput(name="Vendor", target="title", x=0, y=0, width=100, height=20),
        ZoneInput(name="Sum", custom_field="e2e-monetary", x=0, y=30, width=100, height=20),
    )

    made = await ocr.create(
        TemplateSpec(name="Invoices", source_width=1000, source_height=1400, zones=zones)
    )

    assert made.name == "Invoices"
    [stored] = data.ocr.templates
    assert [(z.name, z.custom_field, z.ocr_language) for z in stored.zones] == [
        ("Vendor", None, "eng"),
        ("Sum", 7, "eng"),
    ]


@pytest.mark.parametrize(
    "spec",
    [
        TemplateSpec(name="Invoices"),
        TemplateSpec(source_width=1, source_height=1),
    ],
)
async def test_a_new_template_needs_a_name_and_a_size(spec: TemplateSpec) -> None:
    fake, ocr = service(state())

    with pytest.raises(Validation, match="needs a name"):
        _ = await ocr.create(spec)

    assert fake.sent_writes == []


async def test_repeated_zone_names_and_fields_of_other_targets_are_refused() -> None:
    fake, ocr = service(state(template(1, "Invoices")))
    twice = ZoneInput(name="A", target="title", x=0, y=0, width=10, height=10)
    titled = ZoneInput(name="B", target="title", custom_field=1, x=0, y=0, width=10, height=10)

    with pytest.raises(Validation, match="repeat: A"):
        _ = await ocr.update(1, TemplateSpec(zones=(twice, twice)))
    with pytest.raises(Validation, match="names a custom field"):
        _ = await ocr.update(1, TemplateSpec(zones=(titled,)))

    assert fake.sent_writes == []


async def test_an_update_sends_only_what_is_named() -> None:
    data = state(template(1, "Invoices", match="old"))
    _, ocr = service(data)

    shown = await ocr.update("Invoices", TemplateSpec(enabled=False))

    assert (shown.enabled, shown.match) == (False, "old")
    assert [z.name for z in shown.zones] == ["Top"]


async def test_an_empty_update_is_refused() -> None:
    _, ocr = service(state(template(1, "Invoices")))

    with pytest.raises(Validation, match="Nothing to change"):
        _ = await ocr.update(1, TemplateSpec())


@final
class Locked(FakePaperless):
    """A fake on which the user may see every template but change none (a view grant)."""

    @override
    async def list_ocr_templates(self) -> tuple[OcrTemplate, ...]:
        found = await super().list_ocr_templates()
        return tuple(t.model_copy(update={"user_can_change": False}) for t in found)


async def test_a_template_the_user_may_not_change_is_refused_before_any_confirmation() -> None:
    fake = Locked(state(template(1, "Invoices")), user=ADMIN[0], allow_writes=True)
    ocr = OcrService(fake, fake, TaxonomyResolver(fake, StaticTokenProvider("t"), ttl=1.0))

    with pytest.raises(PermissionDenied, match="belongs to someone else"):
        _ = await ocr.delete(1, confirm=False)
    with pytest.raises(PermissionDenied, match="belongs to someone else"):
        _ = await ocr.update(1, TemplateSpec(enabled=False))

    assert fake.sent_writes == []


async def test_a_template_of_another_user_is_hidden_from_a_restricted_user() -> None:
    data = state(template(1, "Invoices"), template(2, "Shared", owner=None))
    rights = frozenset({"view_ocrtemplate", "change_ocrtemplate", "view_document"})
    data.users.append(FakeUser(id=9, username="ocr-user", permissions=rights))
    _, ocr = service(data, "ocr-user")

    with pytest.raises(NotFound):
        _ = await ocr.get("Invoices")
    shown = await ocr.update("Shared", TemplateSpec(match="x"))

    assert (shown.match, shown.can_change) == ("x", True)


async def test_a_delete_asks_first_and_then_deletes() -> None:
    data = state(template(1, "Invoices"))
    _, ocr = service(data)

    with pytest.raises(ConfirmationRequired, match="its 1 zone are lost"):
        _ = await ocr.delete("Invoices", confirm=False)
    assert len(data.ocr.templates) == 1

    deleted = await ocr.delete("Invoices", confirm=True)

    assert (deleted.id, deleted.name) == (1, "Invoices")
    assert "was deleted" in deleted.message
    assert data.ocr.templates == []


async def test_a_zone_is_tested_on_the_size_given() -> None:
    data = state()
    data.ocr.zone_text[1] = " ACME "
    _, ocr = service(data)
    zone = ZoneShape(x=0, y=0, width=10, height=10, validation_regex="ACME")

    tested = await ocr.test_zone(1, zone, source_width=100, source_height=200)

    assert (tested.raw_text, tested.value, tested.regex_match) == (" ACME ", "ACME", True)


async def test_zone_ocr_asks_first_and_names_documents_and_template() -> None:
    data = state(template(1, "Invoices"))
    _, ocr = service(data)

    with pytest.raises(ConfirmationRequired, match=r"documents 1, 2 with OCR template 'Invoices'"):
        _ = await ocr.run([1, 2], "Invoices", confirm=False)
    with pytest.raises(ConfirmationRequired, match="every enabled OCR template"):
        _ = await ocr.run([1], None, confirm=False)
    assert data.ocr.runs == []

    run = await ocr.run([1, 2], "Invoices", confirm=True)

    assert (run.outcome, run.document_ids) == ("queued", (1, 2))
    assert run.task_id
    assert data.ocr.runs == [((1, 2), 1)]


async def test_zone_ocr_on_a_document_no_template_matches_is_skipped() -> None:
    _, ocr = service(state(template(1, "Invoices", matching_algorithm="none")))

    run = await ocr.run([1], None, confirm=True)

    assert (run.outcome, run.task_id) == ("skipped", None)
    assert "no OCR template applies" in run.message


async def test_zone_ocr_runs_every_matching_template() -> None:
    data = state(template(1, "Invoices", match="invoice", matching_algorithm="any"))
    _, ocr = service(data)

    run = await ocr.run([1], None, confirm=True)

    assert run.outcome == "queued"
    assert data.ocr.runs == [((1,), None)]


async def test_a_document_named_twice_is_refused() -> None:
    fake, ocr = service(state())

    with pytest.raises(Validation, match="more than once"):
        _ = await ocr.run([1, 1], None, confirm=True)

    assert fake.sent_writes == []
