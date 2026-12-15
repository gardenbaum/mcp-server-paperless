"""OCR templates and zone OCR (paperless-ngx 3.6).

An OCR template names rectangles (zones) on the pages of the documents it matches. Zone OCR reads
the text inside each zone and writes it to a field of the document: the title, the archive serial
number, the created date or a custom field. A zone's x, y, width and height are pixels on an image
of the template's source size (``source_width`` by ``source_height``), for example a page that
get_document_pages returned; Paperless scales them to the page it reads.
"""

from typing import Annotated, ClassVar, Final, Literal

from pydantic import BaseModel, ConfigDict, Field

from mcp_server_paperless.domain.documents import NameOrId

type ZoneTarget = Literal["custom_field", "title", "asn", "created"]
type ZoneTransform = Literal[
    "none", "strip", "uppercase", "lowercase", "numeric", "strip_punctuation", "date", "qr_code"
]
# How a template decides which documents it applies to; Paperless's matching rules without auto.
type TemplateMatching = Literal["none", "any", "all", "literal", "regex", "fuzzy"]
type ZoneOcrOutcome = Literal["queued", "skipped"]

# Paperless's default for a zone's language.
DEFAULT_LANGUAGE: Final = "eng"


class OcrZone(BaseModel):
    """A zone of a template as Paperless stores it."""

    model_config: ClassVar[ConfigDict] = ConfigDict(frozen=True)

    id: int | None = None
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
    validation_regex: str = ""
    source_width: int | None = None
    source_height: int | None = None


class OcrTemplate(BaseModel):
    """An OCR template as Paperless stores it, zones in their order."""

    model_config: ClassVar[ConfigDict] = ConfigDict(frozen=True)

    id: int
    name: str
    match: str
    matching_algorithm: TemplateMatching
    is_insensitive: bool
    source_width: int
    source_height: int
    sample_document: int | None
    enabled: bool
    combine_formats: dict[str, str]
    zones: tuple[OcrZone, ...]
    owner: int | None
    user_can_change: bool


class TemplateValues(BaseModel):
    """The settings a create or an update of a template sends; None leaves a setting out.

    ``zones`` replaces every zone of the template, in this order.
    """

    model_config: ClassVar[ConfigDict] = ConfigDict(frozen=True)

    name: str | None = None
    match: str | None = None
    matching_algorithm: TemplateMatching | None = None
    is_insensitive: bool | None = None
    source_width: int | None = None
    source_height: int | None = None
    sample_document: int | None = None
    enabled: bool | None = None
    combine_formats: dict[str, str] | None = None
    zones: tuple[OcrZone, ...] | None = None


class ZoneTest(BaseModel):
    """What test_ocr_zone read in a zone of a document."""

    model_config: ClassVar[ConfigDict] = ConfigDict(frozen=True)

    raw_text: Annotated[str | None, Field(description="The text OCR found in the zone.")]
    value: Annotated[
        str | None, Field(description="The value after the transform; what a run would write.")
    ]
    regex: Annotated[str | None, Field(description="The validation regex that was checked.")]
    regex_match: Annotated[
        bool | None,
        Field(description="Whether the value fully matches the regex; null: not checked."),
    ]


class ZoneOcrStart(BaseModel):
    """What Paperless answered when zone OCR was asked for."""

    model_config: ClassVar[ConfigDict] = ConfigDict(frozen=True)

    task_id: str | None
    skipped: bool = False


# --- What the tools take


class ZoneShape(BaseModel):
    """Where a zone is and how its text is read, as test_ocr_zone takes it."""

    model_config: ClassVar[ConfigDict] = ConfigDict(frozen=True, extra="forbid")

    page: Annotated[
        int | None, Field(description="1 is the first page, -1 the last; default: the first.")
    ] = None
    x: Annotated[int, Field(ge=0, description="Left edge in pixels of the source image.")]
    y: Annotated[int, Field(ge=0, description="Top edge in pixels of the source image.")]
    width: Annotated[int, Field(ge=2, description="Width in pixels.")]
    height: Annotated[int, Field(ge=2, description="Height in pixels.")]
    ocr_language: Annotated[
        str | None,
        Field(description="Tesseract codes joined by +, e.g. deu+eng; default: eng."),
    ] = None
    transform: Annotated[
        ZoneTransform,
        Field(
            description=(
                "What is done to the text: none, strip, uppercase, lowercase, numeric (digits "
                "only), strip_punctuation, date (parsed with date_format), qr_code (reads a code)."
            )
        ),
    ] = "none"
    date_format: Annotated[
        str | None,
        Field(description="With transform date: a strftime format with day, month and year."),
    ] = None
    validation_regex: Annotated[
        str | None, Field(description="The value must fully match it, else it is not written.")
    ] = None
    source_width: Annotated[
        int | None,
        Field(ge=1, description="Only if this zone was drawn on another image size than the rest."),
    ] = None
    source_height: Annotated[
        int | None,
        Field(ge=1, description="Only if this zone was drawn on another image size than the rest."),
    ] = None


class ZoneInput(ZoneShape):
    """One zone of a template, as a tool takes it."""

    name: Annotated[
        str,
        Field(min_length=1, max_length=128, description="Unique in the template, e.g. 'Total'."),
    ]
    target: Annotated[
        ZoneTarget,
        Field(description="Where the value goes: a custom field, the title, the ASN or created."),
    ] = "custom_field"
    custom_field: Annotated[
        NameOrId | None,
        Field(
            description=(
                "With target custom_field: the field's name or id (string, longtext, url, date, "
                "boolean, integer, float or monetary). Left out: the zone is written nowhere."
            )
        ),
    ] = None


class TemplateSpec(BaseModel):
    """What create_ocr_template and update_ocr_template take; None leaves a setting as it is."""

    model_config: ClassVar[ConfigDict] = ConfigDict(frozen=True)

    name: str | None = None
    match: str | None = None
    matching_algorithm: TemplateMatching | None = None
    is_insensitive: bool | None = None
    source_width: int | None = None
    source_height: int | None = None
    sample_document: int | None = None
    enabled: bool | None = None
    combine_formats: dict[str, str] | None = None
    zones: tuple[ZoneInput, ...] | None = None


# --- What the tools return


class ZoneInfo(BaseModel):
    """A zone of a template, with the name of its custom field."""

    model_config: ClassVar[ConfigDict] = ConfigDict(frozen=True)

    name: str
    target: ZoneTarget
    custom_field: Annotated[int | None, Field(description="Id of the target custom field.")]
    custom_field_name: str | None
    page: Annotated[int | None, Field(description="1 first, -1 last; null: the first.")]
    x: int
    y: int
    width: int
    height: int
    ocr_language: Annotated[str, Field(description="Tesseract codes, e.g. deu+eng.")]
    transform: ZoneTransform
    date_format: str
    validation_regex: str
    source_width: Annotated[int | None, Field(description="Null: the template's.")]
    source_height: Annotated[int | None, Field(description="Null: the template's.")]


class OcrTemplateRow(BaseModel):
    """One OCR template in a list."""

    model_config: ClassVar[ConfigDict] = ConfigDict(frozen=True)

    id: int
    name: str
    enabled: bool
    match: str
    matching_algorithm: TemplateMatching
    zones: Annotated[int, Field(description="How many zones it has.")]
    can_change: Annotated[bool, Field(description="Whether the current user may change it.")]


class OcrTemplateListing(BaseModel):
    """The OCR templates the user may see, by name."""

    model_config: ClassVar[ConfigDict] = ConfigDict(frozen=True)

    count: int
    templates: tuple[OcrTemplateRow, ...]


class OcrTemplateInfo(BaseModel):
    """An OCR template with all its settings and zones."""

    model_config: ClassVar[ConfigDict] = ConfigDict(frozen=True)

    id: int
    name: str
    enabled: bool
    match: str
    matching_algorithm: TemplateMatching
    is_insensitive: bool
    source_width: Annotated[int, Field(description="Width of the image the zones are drawn on.")]
    source_height: Annotated[int, Field(description="Height of that image.")]
    sample_document: Annotated[int | None, Field(description="The document it was drawn on.")]
    combine_formats: Annotated[
        dict[str, str],
        Field(description="Per target field, how the values of several zones are joined."),
    ]
    owner: Annotated[int | None, Field(description="User id of the owner; null: shared by all.")]
    can_change: Annotated[bool, Field(description="Whether the current user may change it.")]
    zones: tuple[ZoneInfo, ...]


class OcrTemplateDeletion(BaseModel):
    """The outcome of a confirmed delete_ocr_template."""

    model_config: ClassVar[ConfigDict] = ConfigDict(frozen=True)

    id: int
    name: str
    message: Annotated[str, Field(description="What was deleted.")]


class ZoneOcrRun(BaseModel):
    """The outcome of run_zone_ocr."""

    model_config: ClassVar[ConfigDict] = ConfigDict(frozen=True)

    outcome: Annotated[
        ZoneOcrOutcome,
        Field(description="queued: a background task runs; skipped: no template applies."),
    ]
    task_id: Annotated[str | None, Field(description="Follow it with get_task.")]
    document_ids: tuple[int, ...]
    message: str
