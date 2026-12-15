"""OCR templates and zone OCR: templates found by name or id, zones written with field names.

A template's custom fields are named by name or id and resolved here; a zone may target a custom
field only when its target is ``custom_field``. Writes act on the templates read right before.
Running zone OCR writes into documents, so it asks for a confirmation first.
"""

import contextlib
from typing import TYPE_CHECKING, Final

from mcp_server_paperless.domain.errors import (
    ConfirmationRequired,
    PaperlessMcpError,
    PermissionDenied,
    Validation,
    quoted,
)
from mcp_server_paperless.domain.ocr import (
    DEFAULT_LANGUAGE,
    OcrTemplateDeletion,
    OcrTemplateInfo,
    OcrTemplateListing,
    OcrTemplateRow,
    OcrZone,
    TemplateValues,
    ZoneInfo,
    ZoneOcrRun,
)
from mcp_server_paperless.domain.taxonomy import TaxonomyItem
from mcp_server_paperless.services.taxonomy import pick

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from mcp_server_paperless.domain.documents import NameOrId
    from mcp_server_paperless.domain.ocr import (
        OcrTemplate,
        TemplateSpec,
        ZoneInput,
        ZoneShape,
        ZoneTest,
    )
    from mcp_server_paperless.domain.ports import OcrReader, OcrWriter
    from mcp_server_paperless.services.taxonomy import TaxonomyResolver

KIND: Final = "OCR_template"
TESTED: Final = "test"  # the name of a zone that is only tested, Paperless's default
LISTING: Final = "list_ocr_templates"
WRITTEN: Final = "the title, ASN, created date or custom fields its zones target"


def _described(template: OcrTemplate) -> str:
    return f"OCR template {quoted(template.name)} (id {template.id})"


def _ids(document_ids: Sequence[int]) -> str:
    shown = ", ".join(str(number) for number in document_ids)
    return f"document {shown}" if len(document_ids) == 1 else f"documents {shown}"


def info(template: OcrTemplate, field_names: Mapping[int, str]) -> OcrTemplateInfo:
    """The template as tools show it, with the names of the custom fields its zones fill."""
    return OcrTemplateInfo(
        id=template.id,
        name=template.name,
        enabled=template.enabled,
        match=template.match,
        matching_algorithm=template.matching_algorithm,
        is_insensitive=template.is_insensitive,
        source_width=template.source_width,
        source_height=template.source_height,
        sample_document=template.sample_document,
        combine_formats=template.combine_formats,
        owner=template.owner,
        can_change=template.user_can_change,
        zones=tuple(
            ZoneInfo(
                name=zone.name,
                target=zone.target,
                custom_field=zone.custom_field,
                custom_field_name=None
                if zone.custom_field is None
                else field_names.get(zone.custom_field),
                page=zone.page,
                x=zone.x,
                y=zone.y,
                width=zone.width,
                height=zone.height,
                ocr_language=zone.ocr_language,
                transform=zone.transform,
                date_format=zone.date_format,
                validation_regex=zone.validation_regex,
                source_width=zone.source_width,
                source_height=zone.source_height,
            )
            for zone in template.zones
        ),
    )


class OcrService:
    """Reads and writes OCR templates and runs zone OCR."""

    def __init__(self, reader: OcrReader, writer: OcrWriter, taxonomy: TaxonomyResolver) -> None:
        """Read through ``reader``, write through ``writer``, find custom fields in ``taxonomy``."""
        self._reader: OcrReader = reader
        self._writer: OcrWriter = writer
        self._taxonomy: TaxonomyResolver = taxonomy

    async def list(self) -> OcrTemplateListing:
        """Every template the user may see, by name.

        Raises:
            PermissionDenied: The user may not view OCR templates.
        """
        templates = await self._reader.list_ocr_templates()
        rows = tuple(
            OcrTemplateRow(
                id=t.id,
                name=t.name,
                enabled=t.enabled,
                match=t.match,
                matching_algorithm=t.matching_algorithm,
                zones=len(t.zones),
                can_change=t.user_can_change,
            )
            for t in templates
        )
        return OcrTemplateListing(count=len(rows), templates=rows)

    async def get(self, template: NameOrId) -> OcrTemplateInfo:
        """The template that ``template`` (a name or an id) names, with its zones.

        Raises:
            NotFound: No such template; the hint lists the closest names.
            Ambiguous: The name matches several templates.
            PermissionDenied: The user may not view OCR templates.
        """
        found = await self._find(template)
        return info(await self._reader.get_ocr_template(found.id), await self._field_names(found))

    async def create(self, spec: TemplateSpec) -> OcrTemplateInfo:
        """Create a template; custom fields of zones are resolved before anything is sent.

        Raises:
            Validation: A setting Paperless needs is missing, or a zone is inconsistent.
            NotFound: A custom field matches nothing.
            Ambiguous: A custom field name matches several fields.
            PermissionDenied: The user may not add OCR templates.
        """
        if spec.name is None or spec.source_width is None or spec.source_height is None:
            message = "A new OCR template needs a name, source_width and source_height."
            raise Validation(message, hint="Pass the size of the image the zones are drawn on.")
        values = await self._values(spec)
        made = await self._writer.create_ocr_template(values)
        return info(made, await self._field_names(made))

    async def update(self, template: NameOrId, spec: TemplateSpec) -> OcrTemplateInfo:
        """Change the named settings of a template; zones, if given, replace all of them.

        Raises:
            Validation: Nothing to change, or a zone is inconsistent.
            NotFound: No such template, or a custom field matches nothing.
            Ambiguous: A name matches several templates or fields.
            PermissionDenied: The user may not change OCR templates, or this one.
        """
        found = self._changeable(await self._find(template))
        values = await self._values(spec)
        if not values.model_fields_set:
            message = "Nothing to change: no setting was named."
            raise Validation(message, hint="Name a setting to change.")
        made = await self._writer.update_ocr_template(found.id, values)
        return info(made, await self._field_names(made))

    async def delete(self, template: NameOrId, *, confirm: bool) -> OcrTemplateDeletion:
        """Delete a template for good; without ``confirm`` refuse and say what is lost.

        Raises:
            ConfirmationRequired: ``confirm`` is false. Nothing was changed.
            NotFound: No such template.
            Ambiguous: The name matches several templates.
            PermissionDenied: The user may not delete OCR templates, or this one.
        """
        found = self._changeable(await self._find(template))
        subject = _described(found)
        if not confirm:
            zones = len(found.zones)
            effect = (
                f"delete {subject} for good: its {zones} zone{'' if zones == 1 else 's'} are lost; "
                "values it wrote into documents stay"
            )
            ConfirmationRequired.require(effect, scope=found.zones)
        await self._writer.delete_ocr_template(found.id)
        message = f"{subject[0].upper()}{subject[1:]} was deleted; no document was touched."
        return OcrTemplateDeletion(id=found.id, name=found.name, message=message)

    async def test_zone(
        self, document_id: int, zone: ZoneShape, *, source_width: int, source_height: int
    ) -> ZoneTest:
        """What ``zone`` reads on a document; nothing is written.

        Raises:
            NotFound: The file of the document is missing.
            Validation: No such document (Paperless answers 400), or Paperless rejected the zone.
            PermissionDenied: The user may not view OCR templates or the document.
        """
        tested = OcrZone(
            name=TESTED,
            page=zone.page,
            x=zone.x,
            y=zone.y,
            width=zone.width,
            height=zone.height,
            ocr_language=zone.ocr_language or DEFAULT_LANGUAGE,
            transform=zone.transform,
            date_format=zone.date_format or "",
            validation_regex=zone.validation_regex or "",
            source_width=zone.source_width or source_width,
            source_height=zone.source_height or source_height,
        )
        return await self._reader.test_ocr_zone(document_id, tested)

    async def run(
        self, document_ids: Sequence[int], template: NameOrId | None, *, confirm: bool
    ) -> ZoneOcrRun:
        """Queue zone OCR on documents, with one template or with every one that matches.

        Raises:
            ConfirmationRequired: ``confirm`` is false. Nothing was changed.
            Validation: A document is named twice.
            NotFound: No such template or document.
            Ambiguous: The template name matches several templates.
            PermissionDenied: The user may not change a document.
        """
        if len(set(document_ids)) != len(document_ids):
            message = "A document is named more than once."
            raise Validation(message, hint="Name each document once.")
        found = None if template is None else await self._find(template)
        using = (
            "every enabled OCR template that matches each document"
            if found is None
            else _described(found)
        )
        if not confirm:
            effect = (
                f"run zone OCR on {_ids(document_ids)} with {using}: the values read overwrite "
                f"{WRITTEN}"
            )
            ConfirmationRequired.require(effect, scope=tuple(document_ids))
        started = await self._writer.run_zone_ocr(document_ids, None if found is None else found.id)
        if started.skipped:
            message = f"Nothing was run on {_ids(document_ids)}: no OCR template applies to it."
            return ZoneOcrRun(
                outcome="skipped", task_id=None, document_ids=tuple(document_ids), message=message
            )
        message = (
            f"Zone OCR is queued on {_ids(document_ids)} with {using}; follow the task with "
            "get_task, then read the documents."
        )
        return ZoneOcrRun(
            outcome="queued",
            task_id=started.task_id,
            document_ids=tuple(document_ids),
            message=message,
        )

    async def _values(self, spec: TemplateSpec) -> TemplateValues:
        """The settings to send; zones with custom fields resolved to ids."""
        values: dict[str, object] = spec.model_dump(exclude_none=True, exclude={"zones"})
        if spec.zones is not None:
            names = [zone.name for zone in spec.zones]
            repeated = sorted({name for name in names if names.count(name) > 1})
            if repeated:
                message = f"Zone names repeat: {', '.join(repeated)}."
                raise Validation(message, hint="Give every zone of a template its own name.")
            values["zones"] = tuple([await self._zone(zone) for zone in spec.zones])
        return TemplateValues.model_validate(values)

    async def _zone(self, zone: ZoneInput) -> OcrZone:
        field_id = None
        if zone.custom_field is not None:
            if zone.target != "custom_field":
                message = (
                    f"Zone {quoted(zone.name)} targets {zone.target} but names a custom field."
                )
                raise Validation(message, hint="Name a custom field only with target custom_field.")
            field = await self._taxonomy.resolve("custom_field", zone.custom_field)
            field_id = field.id
        return OcrZone(
            name=zone.name,
            target=zone.target,
            custom_field=field_id,
            page=zone.page,
            x=zone.x,
            y=zone.y,
            width=zone.width,
            height=zone.height,
            ocr_language=zone.ocr_language or DEFAULT_LANGUAGE,
            transform=zone.transform,
            date_format=zone.date_format or "",
            validation_regex=zone.validation_regex or "",
            source_width=zone.source_width,
            source_height=zone.source_height,
        )

    async def _find(self, template: NameOrId) -> OcrTemplate:
        templates = await self._reader.list_ocr_templates()
        rows = [
            TaxonomyItem(id=t.id, name=t.name, document_count=None, owner=t.owner)
            for t in templates
        ]
        wanted = pick(KIND, rows, template, listing=LISTING, role="template").id
        return next(t for t in templates if t.id == wanted)

    @staticmethod
    def _changeable(template: OcrTemplate) -> OcrTemplate:
        """``template`` if the user may change it; else the refusal, before any confirmation."""
        if not template.user_can_change:
            message = f"The user may not change {_described(template)}: it belongs to someone else."
            raise PermissionDenied(message, hint="Ask its owner, or create a template of your own.")
        return template

    async def _field_names(self, template: OcrTemplate) -> dict[int, str]:
        """Names of custom fields, looked up only if a zone targets one; a failure costs names."""
        names: dict[int, str] = {}
        if any(zone.custom_field is not None for zone in template.zones):
            with contextlib.suppress(PaperlessMcpError):
                names = {item.id: item.name for item in await self._taxonomy.items("custom_field")}
        return names
