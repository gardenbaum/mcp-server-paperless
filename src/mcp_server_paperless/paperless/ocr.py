"""OcrReader and OcrWriter on ``/api/ocr_templates/`` and the zone OCR actions (3.6).

Paperless lists templates by name and filters them by the user's permissions; a user without the
global ``view_ocrtemplate`` permission gets a 403. A template's zones are written as a whole: a
PATCH with ``zones`` deletes the old ones and stores the new ones in the order sent. Zone OCR on
one document answers ``skipped`` when no template applies; on several it queues one task.
"""

from typing import TYPE_CHECKING

from pydantic import BaseModel

from mcp_server_paperless.domain.errors import NotFound, PaperlessMcpError
from mcp_server_paperless.domain.ocr import (
    DEFAULT_LANGUAGE,
    OcrTemplate,
    OcrZone,
    ZoneOcrStart,
    ZoneTarget,
    ZoneTest,
    ZoneTransform,
)
from mcp_server_paperless.paperless.pagination import MAX_ITEMS, Page, collect
from mcp_server_paperless.paperless.taxonomy import ALGORITHM_NAMES, ALGORITHMS

if TYPE_CHECKING:
    from collections.abc import Sequence

    from mcp_server_paperless.domain.ocr import TemplateValues
    from mcp_server_paperless.paperless.client import PaperlessClient

PATH = "/api/ocr_templates/"
TEST_ZONE = f"{PATH}test-zone/"
RUN_ONE = "/api/documents/{}/run-zone-ocr/"
RUN_MANY = "/api/documents/run_zone_ocr/"


class _Zone(BaseModel):
    id: int
    name: str
    target: ZoneTarget = "custom_field"
    custom_field: int | None = None
    page: int | None = None
    x: int
    y: int
    width: int
    height: int
    ocr_language: str = DEFAULT_LANGUAGE
    transform: ZoneTransform = "none"
    date_format: str = ""
    order: int = 0
    zone_source_width: int | None = None
    zone_source_height: int | None = None
    validation_regex: str = ""


class _Row(BaseModel):
    id: int
    name: str
    match: str = ""
    matching_algorithm: int = 0
    is_insensitive: bool = True
    source_width: int
    source_height: int
    sample_document: int | None = None
    enabled: bool = True
    combine_formats: dict[str, str] | None = None
    zones: list[_Zone] = []
    owner: int | None = None
    user_can_change: bool


class _Tested(BaseModel):
    raw_text: str | None
    value: str | None
    regex: str | None
    regex_match: bool | None


class _Queued(BaseModel):
    result: str
    task_id: str | None = None


def _zone(row: _Zone) -> OcrZone:
    return OcrZone(
        id=row.id,
        name=row.name,
        target=row.target,
        custom_field=row.custom_field,
        page=row.page,
        x=row.x,
        y=row.y,
        width=row.width,
        height=row.height,
        ocr_language=row.ocr_language,
        transform=row.transform,
        date_format=row.date_format,
        validation_regex=row.validation_regex,
        source_width=row.zone_source_width,
        source_height=row.zone_source_height,
    )


def _template(row: _Row) -> OcrTemplate:
    algorithm = ALGORITHM_NAMES.get(row.matching_algorithm, "none")
    return OcrTemplate(
        id=row.id,
        name=row.name,
        match=row.match,
        matching_algorithm="none" if algorithm == "auto" else algorithm,
        is_insensitive=row.is_insensitive,
        source_width=row.source_width,
        source_height=row.source_height,
        sample_document=row.sample_document,
        enabled=row.enabled,
        combine_formats=row.combine_formats or {},
        zones=tuple(_zone(zone) for zone in sorted(row.zones, key=lambda z: (z.order, z.id))),
        owner=row.owner,
        user_can_change=row.user_can_change,
    )


def zone_body(zone: OcrZone, order: int | None) -> dict[str, object]:
    """A zone under Paperless's names; ``order`` is its place in a template (None: a test)."""
    body: dict[str, object] = {
        "name": zone.name,
        "x": zone.x,
        "y": zone.y,
        "width": zone.width,
        "height": zone.height,
        "page": zone.page,
        "transform": zone.transform,
        "date_format": zone.date_format,
        "validation_regex": zone.validation_regex,
        "ocr_language": zone.ocr_language,
    }
    if order is not None:
        body["target"] = zone.target
        body["custom_field"] = zone.custom_field
        body["order"] = order
    if zone.source_width is not None:
        body["zone_source_width"] = zone.source_width
    if zone.source_height is not None:
        body["zone_source_height"] = zone.source_height
    return body


def _body(values: TemplateValues) -> dict[str, object]:
    """The request body for the settings ``values`` sets, under Paperless's names."""
    plain = {"name", "match", "is_insensitive", "source_width", "source_height", "enabled"}
    body: dict[str, object] = values.model_dump(
        include=plain | {"combine_formats", "sample_document"}, exclude_none=True
    )
    if values.matching_algorithm is not None:
        body["matching_algorithm"] = ALGORITHMS[values.matching_algorithm]
    if values.zones is not None:
        body["zones"] = [zone_body(zone, order) for order, zone in enumerate(values.zones)]
    return body


def unseen_template(template_id: int) -> NotFound:
    """The error for a template that does not exist or that the user may not see."""
    message = f"No OCR template {template_id} exists that this user may see."
    return NotFound(message, hint="Call list_ocr_templates to see the templates you can use.")


def missing_document(document_id: int) -> NotFound:
    """The error for a document that is not there, is hidden, or has lost its file."""
    message = f"Document {document_id} does not exist, is not visible, or its file is missing."
    return NotFound(message, hint="Check the id with get_document.")


class PaperlessOcrReader:
    """``OcrReader`` over the Paperless REST API."""

    def __init__(self, client: PaperlessClient) -> None:
        """Read through ``client``."""
        self._client: PaperlessClient = client

    async def list_ocr_templates(self) -> tuple[OcrTemplate, ...]:
        """See ``OcrReader.list_ocr_templates``.

        Raises:
            PaperlessMcpError: More than ``MAX_ITEMS`` templates.
        """
        collected = await collect(self._client, PATH, Page[_Row])
        if collected.truncated:
            message = (
                f"Paperless has more than {MAX_ITEMS} OCR templates; this server reads up to that."
            )
            raise PaperlessMcpError(message)
        return tuple(_template(row) for row in collected.items)

    async def get_ocr_template(self, template_id: int) -> OcrTemplate:
        """See ``OcrReader.get_ocr_template``."""
        try:
            return _template(await self._client.get(f"{PATH}{template_id}/", _Row))
        except NotFound:
            raise unseen_template(template_id) from None

    async def test_ocr_zone(self, document_id: int, zone: OcrZone) -> ZoneTest:
        """See ``OcrReader.test_ocr_zone``."""
        body = {"document": document_id, "zone": zone_body(zone, None)}
        try:
            row = await self._client.call("POST", TEST_ZONE, _Tested, json=body, retry=False)
        except NotFound:
            raise missing_document(document_id) from None
        return ZoneTest(
            raw_text=row.raw_text, value=row.value, regex=row.regex, regex_match=row.regex_match
        )


class PaperlessOcrWriter:
    """``OcrWriter`` over the Paperless REST API."""

    def __init__(self, client: PaperlessClient) -> None:
        """Write through ``client``."""
        self._client: PaperlessClient = client

    async def create_ocr_template(self, values: TemplateValues) -> OcrTemplate:
        """See ``OcrWriter.create_ocr_template``."""
        row = await self._client.call("POST", PATH, _Row, json=_body(values), retry=False)
        return _template(row)

    async def update_ocr_template(self, template_id: int, values: TemplateValues) -> OcrTemplate:
        """See ``OcrWriter.update_ocr_template``."""
        try:
            row = await self._client.call(
                "PATCH", f"{PATH}{template_id}/", _Row, json=_body(values)
            )
        except NotFound:
            raise unseen_template(template_id) from None
        return _template(row)

    async def delete_ocr_template(self, template_id: int) -> None:
        """See ``OcrWriter.delete_ocr_template``."""
        try:
            _ = await self._client.request("DELETE", f"{PATH}{template_id}/")
        except NotFound:
            raise unseen_template(template_id) from None

    async def run_zone_ocr(
        self, document_ids: Sequence[int], template_id: int | None
    ) -> ZoneOcrStart:
        """See ``OcrWriter.run_zone_ocr``; ``from_webui`` is always false."""
        body: dict[str, object] = {"from_webui": False}
        if template_id is not None:
            body["template"] = template_id
        if len(document_ids) == 1:
            [document_id] = document_ids
            try:
                row = await self._client.call(
                    "POST", RUN_ONE.format(document_id), _Queued, json=body, retry=False
                )
            except NotFound:
                raise missing_document(document_id) from None
        else:
            body["documents"] = list(document_ids)
            row = await self._client.call("POST", RUN_MANY, _Queued, json=body, retry=False)
        return ZoneOcrStart(task_id=row.task_id, skipped=row.result == "skipped")
