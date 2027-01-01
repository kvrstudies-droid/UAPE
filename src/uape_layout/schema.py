from typing import Annotated, Any, Dict, List, Literal, Optional, Tuple, Union

from pydantic import BaseModel, Field, SerializerFunctionWrapHandler, model_serializer


class TextSpan(BaseModel):
    kind: Literal["text"] = "text"
    text: str
    bold: bool = False
    italic: bool = False
    code: bool = False
    sub: bool = False
    super: bool = False
    underline: bool = False
    link: Optional[str] = None

    @model_serializer(mode="wrap")
    def _serialize_omit_false_extended_flags(
        self, handler: SerializerFunctionWrapHandler
    ) -> dict[str, object]:
        data = handler(self)
        for key in ("sub", "super", "underline"):
            if data.get(key) is False:
                data.pop(key, None)
        return data


class MathSpan(BaseModel):
    kind: Literal["math"] = "math"
    latex: str  # Rendered inside Typst via @preview/mitex:0.2.8
    display: bool = False


InlineNode = Annotated[Union[TextSpan, MathSpan], Field(discriminator="kind")]


class BaseBlock(BaseModel):
    id: str
    lang: str = "en"


class HeadingNode(BaseBlock):
    type: Literal["heading"] = "heading"
    level: int = Field(ge=1, le=6)
    spans: List[InlineNode]


class ParagraphNode(BaseBlock):
    type: Literal["paragraph"] = "paragraph"
    spans: List[InlineNode]


class ListNode(BaseBlock):
    type: Literal["list"] = "list"
    ordered: bool = False
    items: List[List[InlineNode]]


class TableCell(BaseModel):
    spans: List[InlineNode]
    colspan: int = Field(default=1, ge=1)
    rowspan: int = Field(default=1, ge=1)
    is_header: bool = False


class TableNode(BaseBlock):
    type: Literal["table"] = "table"
    headers: List[TableCell]
    rows: List[List[TableCell]]
    column_widths: List[float]  # Normalized fractional weights (e.g., [1.0, 2.0, 1.0])


class ImageNode(BaseBlock):
    type: Literal["image"] = "image"
    asset_rel_path: str  # Relative to Typst --root
    alt_text: str
    caption: Optional[str] = None
    width_pt: float = Field(default=360.0, gt=0.0)
    fallback_summary: Optional[str] = None
    figure_id: Optional[str] = None
    # Source-aware critic intent: exact labels the renderer must preserve
    # (node/edge labels for diagrams, categories/titles for charts).
    # Empty for externally supplied assets with no declarative source.
    expected_labels: List[str] = Field(default_factory=list)


class StemPlotNode(BaseBlock):
    type: Literal["stem_plot"] = "stem_plot"
    code: str
    alt_text: str = "Generated STEM figure"
    caption: Optional[str] = None
    width_pt: float = Field(default=240.0, gt=0.0)
    align: Literal["left", "right", "center"] = "right"
    wrap_mode: Literal["contour", "rectangular", "none"] = "contour"
    padding_pt: float = Field(default=10.0, ge=0.0)
    # Populated deterministically by Stages 2 and 3:
    svg_rel_path: Optional[str] = None
    padded_width_pt: Optional[float] = None
    padded_height_pt: Optional[float] = None
    polygon_points: Optional[List[Tuple[float, float]]] = None
    occupancy_grid: Optional[List[List[bool]]] = None


class DiagnosticCalloutNode(BaseBlock):
    type: Literal["diagnostic"] = "diagnostic"
    source_id: str
    severity: Literal["warning", "error"] = "error"
    summary: str
    stderr_excerpt: str
    reader_visible: bool = True
    reader_message: Optional[str] = None
    figure_id: Optional[str] = None


class TitleNode(BaseBlock):
    type: Literal["title"] = "title"
    spans: List[InlineNode]
    content_type: Literal["chapter", "section", "appendix"] = "section"


class CodeBlockNode(BaseBlock):
    type: Literal["code_block"] = "code_block"
    code: str
    language: Optional[str] = None


class MathBlockNode(BaseBlock):
    type: Literal["math_block"] = "math_block"
    latex: str


class McqOption(BaseModel):
    label: str
    content: List[InlineNode]


class McqNode(BaseBlock):
    type: Literal["mcq"] = "mcq"
    kind: Literal["single", "multi", "numerical", "composite"] = "single"
    question_number: str
    stem: List[InlineNode]
    options: List[McqOption] = Field(default_factory=list)
    answers: List[str] = Field(default_factory=list)
    explanation: List[List[InlineNode]] = Field(default_factory=list)
    typology: Optional[str] = None
    spec: Optional[Dict[str, Any]] = None


class CalloutNode(BaseBlock):
    type: Literal["callout"] = "callout"
    kind: Literal[
        "note",
        "warning",
        "info",
        "tip",
        "example",
        "definition",
        "theorem",
    ] = "note"
    title: str = ""
    spans: List[InlineNode]


class SourceAttributionNode(BaseBlock):
    type: Literal["source_attribution"] = "source_attribution"
    spans: List[InlineNode]


class PromotionNode(BaseBlock):
    type: Literal["promotion"] = "promotion"
    heading: str
    links: List[List[InlineNode]]


DocumentBlock = Annotated[
    Union[
        HeadingNode,
        ParagraphNode,
        ListNode,
        TableNode,
        ImageNode,
        StemPlotNode,
        DiagnosticCalloutNode,
        TitleNode,
        CodeBlockNode,
        MathBlockNode,
        McqNode,
        CalloutNode,
        SourceAttributionNode,
        PromotionNode,
    ],
    Field(discriminator="type"),
]

DocumentIR = List[DocumentBlock]


class DocumentManifest(BaseModel):
    schema_version: Literal["1.0.0"] = "1.0.0"
    doc_title: str = "Untitled Document"
    default_lang: str = "en"
    region: str = "US"
    blocks: DocumentIR
    document_id: Optional[str] = None
    page_preset: Optional[str] = None
    font_primary_te: Optional[str] = None
    font_sans_te: Optional[str] = None
