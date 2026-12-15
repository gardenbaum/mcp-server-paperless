"""The OCR part of FakePaperless: templates and zone OCR as paperless-ngx 3.6.1 handles them.

Read in the source of 3.6.1 (documents/serialisers.py, views.py, zone_ocr.py). The fake does no
OCR: a tested zone reads the text a test put into ``OcrData.zone_text`` for the document, or
nothing. A run of zone OCR is recorded and finishes at once, writing nothing.
"""

import dataclasses
import re
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Final, Protocol

from fakes.document_values import reject
from mcp_server_paperless.domain.errors import PermissionDenied
from mcp_server_paperless.domain.ocr import OcrTemplate, OcrZone, ZoneTest
from mcp_server_paperless.paperless.ocr import unseen_template

if TYPE_CHECKING:
    from collections.abc import Mapping

    from mcp_server_paperless.domain.ocr import TemplateMatching, TemplateValues

# The data types a zone may fill (OCR_SUPPORTED_FIELD_TYPES).
SUPPORTED: Final = frozenset(
    {"string", "url", "date", "integer", "float", "monetary", "longtext", "boolean"}
)
LANGUAGE: Final = re.compile(r"[A-Za-z0-9_]+(/[A-Za-z0-9_]+)?(\+[A-Za-z0-9_]+(/[A-Za-z0-9_]+)?)*")


class FakeUser(Protocol):
    """What the fake needs of a user."""

    @property
    def id(self) -> int: ...

    @property
    def is_superuser(self) -> bool: ...

    def has(self, permission: str) -> bool: ...


class FakeDocument(Protocol):
    """What the fake needs of a document."""

    @property
    def id(self) -> int: ...

    @property
    def content(self) -> str: ...


class FakeCustomField(Protocol):
    """What the fake needs of a custom field."""

    @property
    def data_type(self) -> str: ...


@dataclass(kw_only=True)
class FakeOcrTemplate:
    """An OCR template; its owner is its creator."""

    id: int
    name: str
    owner: int | None
    match: str = ""
    matching_algorithm: TemplateMatching = "any"
    is_insensitive: bool = True
    source_width: int
    source_height: int
    sample_document: int | None = None
    enabled: bool = True
    combine_formats: dict[str, str] = field(default_factory=dict[str, str])
    zones: list[OcrZone] = field(default_factory=list[OcrZone])

    def visible_to(self, user: FakeUser) -> bool:
        """``permitted_object_ids`` without grants: the owner, a superuser, or no owner."""
        return user.is_superuser or self.owner in {None, user.id}


@dataclass
class OcrData:
    """The templates, the next zone id, the text a zone reads and the runs, oldest first."""

    templates: list[FakeOcrTemplate] = field(default_factory=list[FakeOcrTemplate])
    next_zone: int = 1
    zone_text: dict[int, str] = field(default_factory=dict[int, str])
    runs: list[tuple[tuple[int, ...], int | None]] = field(
        default_factory=list[tuple[tuple[int, ...], int | None]]
    )


def denied() -> PermissionDenied:
    return PermissionDenied("The Paperless user may not perform this action.")


def allowed(user: FakeUser, action: str) -> None:
    """The global permission of an action on templates: ``view_ocrtemplate``, ..."""
    if not user.has(f"{action}_ocrtemplate"):
        raise denied()


def visible(data: OcrData, user: FakeUser, template_id: int) -> FakeOcrTemplate:
    found = [t for t in data.templates if t.id == template_id and t.visible_to(user)]
    if not found:
        raise unseen_template(template_id)
    return found[0]


def shown(template: FakeOcrTemplate, user: FakeUser) -> OcrTemplate:
    return OcrTemplate(
        id=template.id,
        name=template.name,
        match=template.match,
        matching_algorithm=template.matching_algorithm,
        is_insensitive=template.is_insensitive,
        source_width=template.source_width,
        source_height=template.source_height,
        sample_document=template.sample_document,
        enabled=template.enabled,
        combine_formats=dict(template.combine_formats),
        zones=tuple(template.zones),
        owner=template.owner,
        user_can_change=user.is_superuser or template.owner in {None, user.id},
    )


def listed(data: OcrData, user: FakeUser) -> tuple[OcrTemplate, ...]:
    allowed(user, "view")
    found = [t for t in data.templates if t.visible_to(user)]
    return tuple(shown(t, user) for t in sorted(found, key=lambda t: (t.name, t.id)))


def check_zone(zone: OcrZone, fields: Mapping[int, FakeCustomField]) -> None:
    """``OcrTemplateZoneSerializer``'s checks (400)."""
    if not zone.name.strip():
        reject("zones.name", "This field may not be blank.")
    if not LANGUAGE.fullmatch(zone.ocr_language):
        reject("zones.ocr_language", "Use Tesseract language codes joined by '+', e.g. 'deu+eng'.")
    if zone.page is not None and zone.page != -1 and zone.page < 1:
        reject("zones.page", "Page must be positive or -1 for the last page.")
    if zone.date_format and not re.search(r"%[Yy]", zone.date_format.replace("%%", "")):
        reject("zones.date_format", "The date format must include the day, month and year.")
    if zone.custom_field is not None:
        if zone.custom_field not in fields:
            reject(
                "zones.custom_field", f'Invalid pk "{zone.custom_field}" - object does not exist.'
            )
        data_type = fields[zone.custom_field].data_type
        if data_type not in SUPPORTED:
            reject("zones.custom_field", f"Custom field type '{data_type}' is not supported.")
        if zone.target != "custom_field":
            reject("zones.custom_field", "Only zones targeting a custom field can set one.")


def _check(template: FakeOcrTemplate, fields: Mapping[int, FakeCustomField]) -> None:
    """``OcrTemplateSerializer.validate``: unique zone names, zones inside their source."""
    if not template.name.strip():
        reject("name", "This field may not be blank.")
    names = [zone.name for zone in template.zones]
    repeated = sorted({name for name in names if names.count(name) > 1})
    if repeated:
        reject("zones", f"Zone names must be unique: {', '.join(repeated)}")
    for zone in template.zones:
        check_zone(zone, fields)
        width = zone.source_width or template.source_width
        height = zone.source_height or template.source_height
        if zone.x + zone.width > width or zone.y + zone.height > height:
            reject("zones", f"Zone '{zone.name}' extends beyond its source dimensions.")


def _apply(data: OcrData, template: FakeOcrTemplate, values: TemplateValues) -> None:
    if values.name is not None:
        template.name = values.name
    if values.match is not None:
        template.match = values.match
    if values.matching_algorithm is not None:
        template.matching_algorithm = values.matching_algorithm
    if values.is_insensitive is not None:
        template.is_insensitive = values.is_insensitive
    if values.enabled is not None:
        template.enabled = values.enabled
    template.source_width = values.source_width or template.source_width
    template.source_height = values.source_height or template.source_height
    if values.sample_document is not None:
        template.sample_document = values.sample_document
    if values.combine_formats is not None:
        template.combine_formats = dict(values.combine_formats)
    _zones(data, template, values)


def _zones(data: OcrData, template: FakeOcrTemplate, values: TemplateValues) -> None:
    """New zones replace the old ones, with new ids."""
    if values.zones is not None:
        template.zones = []
        for zone in values.zones:
            template.zones.append(zone.model_copy(update={"id": data.next_zone}))
            data.next_zone += 1


def _unique(data: OcrData, template: FakeOcrTemplate) -> None:
    if any(
        t.id != template.id and t.name == template.name and t.owner == template.owner
        for t in data.templates
    ):
        reject("non_field_errors", "Object violates owner / name unique constraint")


def create(
    data: OcrData, user: FakeUser, values: TemplateValues, fields: Mapping[int, FakeCustomField]
) -> OcrTemplate:
    allowed(user, "add")
    if values.name is None or values.source_width is None or values.source_height is None:
        reject("name", "This field is required.")
    template = FakeOcrTemplate(
        id=max((t.id for t in data.templates), default=0) + 1,
        name=values.name,
        owner=user.id,
        source_width=values.source_width,
        source_height=values.source_height,
    )
    _apply(data, template, values)
    _check(template, fields)
    _unique(data, template)
    data.templates.append(template)
    return shown(template, user)


def update(
    data: OcrData,
    user: FakeUser,
    template_id: int,
    values: TemplateValues,
    fields: Mapping[int, FakeCustomField],
) -> OcrTemplate:
    allowed(user, "change")
    template = visible(data, user, template_id)
    if not shown(template, user).user_can_change:
        raise denied()
    changed = dataclasses.replace(template, zones=list(template.zones))
    _apply(data, changed, values)
    _check(changed, fields)
    _unique(data, changed)
    data.templates[data.templates.index(template)] = changed
    template = changed
    return shown(template, user)


def delete(data: OcrData, user: FakeUser, template_id: int) -> None:
    allowed(user, "delete")
    template = visible(data, user, template_id)
    if not shown(template, user).user_can_change:
        raise denied()
    data.templates.remove(template)


def tested_zone(
    data: OcrData, user: FakeUser, document: FakeDocument | None, zone: OcrZone
) -> ZoneTest:
    """``test_zone``: view permissions on templates and documents, then the document (400).

    ``document`` is None when it does not exist or the user may not see it.
    """
    allowed(user, "view")
    if not user.has("view_document"):
        raise denied()
    if document is None:
        reject("document", "Invalid pk - object does not exist.")
    check_zone(zone, {})
    text = data.zone_text.get(document.id)
    value = None if text is None else text.strip()
    regex_match = (
        None
        if not zone.validation_regex or value is None
        else re.fullmatch(zone.validation_regex, value) is not None
    )
    return ZoneTest(
        raw_text=text, value=value, regex=zone.validation_regex, regex_match=regex_match
    )


def matches(template: FakeOcrTemplate, content: str) -> bool:
    """Paperless's ``matches`` for the matching rules of a template."""
    flags = re.IGNORECASE if template.is_insensitive else 0
    words = template.match.split()
    found = {
        "none": False,
        "any": any(re.search(rf"\b{re.escape(w)}\b", content, flags) for w in words),
        "all": bool(words)
        and all(re.search(rf"\b{re.escape(w)}\b", content, flags) for w in words),
        "literal": bool(template.match) and re.search(re.escape(template.match), content, flags),
        "regex": bool(template.match) and re.search(template.match, content, flags),
        "fuzzy": bool(template.match) and re.search(re.escape(template.match), content, flags),
    }[template.matching_algorithm]
    return bool(found)


def template_of(data: OcrData, user: FakeUser, template_id: int | None) -> FakeOcrTemplate | None:
    """The template field of the run serializer: one the user may view, else a 400."""
    if template_id is None:
        return None
    found = (
        [t for t in data.templates if t.id == template_id and t.visible_to(user)]
        if user.has("view_ocrtemplate")
        else []
    )
    if not found:
        reject("template", f'Invalid pk "{template_id}" - object does not exist.')
    return found[0]


def applies(data: OcrData, user: FakeUser, document: FakeDocument) -> bool:
    """Whether an enabled template the user sees matches the document (a manual run)."""
    return any(
        t.enabled and t.visible_to(user) and matches(t, document.content) for t in data.templates
    )
