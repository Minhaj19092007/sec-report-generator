from typing import List, Dict, Any, Optional, Union
from pydantic import BaseModel, Field

class SourceLocation(BaseModel):
    part_type: str = "body"  # body, header, footer, table, nested_table, textbox, footnote, endnote
    section_index: int = 0
    paragraph_index: Optional[int] = None
    table_index: Optional[int] = None
    row_index: Optional[int] = None
    col_index: Optional[int] = None
    cell_paragraph_index: Optional[int] = None
    textbox_id: Optional[str] = None
    xpath: Optional[str] = None
    readable_location: str = ""

class FormattingMetadata(BaseModel):
    is_bold: bool = False
    is_italic: bool = False
    is_underline: bool = False
    font_name: Optional[str] = None
    font_size_pt: Optional[float] = None
    color_rgb: Optional[str] = None
    highlight: Optional[str] = None
    style_name: Optional[str] = None
    alignment: Optional[str] = None
    list_level: Optional[int] = None
    list_num_id: Optional[int] = None
    is_hyperlink: bool = False
    hyperlink_target: Optional[str] = None
    hyperlink_r_id: Optional[str] = None

class ExtractedSegment(BaseModel):
    segment_id: str
    source_location: SourceLocation
    raw_text: str
    normalized_text: str
    formatting: FormattingMetadata
    runs: List[Dict[str, Any]] = Field(default_factory=list)
    element_type: str = "paragraph"  # paragraph, table_cell, textbox_paragraph, header_paragraph, footer_paragraph, footnote, endnote
    is_empty: bool = False

class ExtractionDiagnostics(BaseModel):
    total_paragraphs_discovered: int = 0
    text_bearing_paragraphs: int = 0
    total_segments_extracted: int = 0
    tables_count: int = 0
    table_rows_count: int = 0
    table_cells_count: int = 0
    nested_tables_count: int = 0
    headers_count: int = 0
    footers_count: int = 0
    textboxes_count: int = 0
    hyperlinks_count: int = 0
    footnotes_count: int = 0
    unsupported_elements: List[Dict[str, Any]] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)
    extraction_status: str = "SUCCESS"  # SUCCESS, PARTIAL, FAILED
    coverage_summary: str = ""

class ExtractionManifest(BaseModel):
    document_path: str
    total_segments: int
    segments: List[ExtractedSegment] = Field(default_factory=list)
    diagnostics: ExtractionDiagnostics
    unsupported_elements: List[Dict[str, Any]] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)
    reading_order_fidelity: str = "sequential_ooxml_document_order"

class DocumentElement(BaseModel):
    id: str
    category: str
    label: str
    current_value: Any
    current_thumbnail: Optional[str] = None
    location: str
    element_ref: Dict[str, Any] = Field(default_factory=dict)
    replacement_type: str  # text, textarea, date, image, url, table
    is_editable: bool = True
    confidence: str = "high"  # high, medium, low, Needs confirmation
    confidence_reason: Optional[str] = None
    confirmation_prompt: Optional[str] = None
    table_metadata: Optional[Dict[str, Any]] = None
    image_metadata: Optional[Dict[str, Any]] = None
    formatting_metadata: Optional[Dict[str, Any]] = None
    source_segment_id: Optional[str] = None
    source_location: Optional[SourceLocation] = None

class AnalysisSummary(BaseModel):
    total_elements: int
    editable_elements: int
    images_count: int
    tables_count: int
    links_count: int
    needs_confirmation_count: int

class AnalysisResponse(BaseModel):
    document_id: str
    filename: str
    file_type: str  # docx or pdf
    file_size: int
    summary: AnalysisSummary
    categories: List[str]
    elements: List[DocumentElement]
    unsupported_notes: Optional[List[str]] = None
    extracted_segments: List[ExtractedSegment] = Field(default_factory=list)
    diagnostics: Optional[ExtractionDiagnostics] = None
    unclassified_elements: List[DocumentElement] = Field(default_factory=list)

class PhotoGalleryItem(BaseModel):
    image_file_id: str
    filename: Optional[str] = None
    width: Optional[int] = None
    height: Optional[int] = None
    size_bytes: Optional[int] = None
    thumbnail: Optional[str] = None
    caption: Optional[str] = None
    order: int = 0

class SDGGoalInfo(BaseModel):
    number: int
    name: str
    short_name: str
    color_hex: str
    icon_path: str
    description: str

class SDGRecommendationItem(BaseModel):
    number: int
    name: str
    relevance_score: float  # 0.0 to 1.0
    confidence: str  # "Strong" | "Moderate"
    reason: str
    selected_by_default: bool = False

class SDGRecommendationResponse(BaseModel):
    event_title: str
    provider: str  # "gemini" | "heuristic_fallback"
    is_fallback: bool
    provider_message: str
    recommendations: List[SDGRecommendationItem]
    suggested_paragraph: str

class SDGParagraphRequest(BaseModel):
    event_title: str
    selected_sdg_numbers: List[int]
    description: Optional[str] = None

class SDGParagraphResponse(BaseModel):
    paragraph: str
    provider: str
    is_fallback: bool

class ElementModification(BaseModel):
    element_id: str
    replacement_type: str
    text_value: Optional[str] = None
    date_value: Optional[str] = None
    url_value: Optional[str] = None
    table_value: Optional[Union[List[List[Any]], List[Dict[str, Any]]]] = None
    image_file_id: Optional[str] = None
    image_base64: Optional[str] = None
    image_mode: Optional[str] = "preserve_aspect"  # preserve_aspect, preserve_dimensions, fit
    confirmed: Optional[bool] = False
    gallery_photos: Optional[List[PhotoGalleryItem]] = None
    selected_sdgs: Optional[List[int]] = None
    sdg_paragraph: Optional[str] = None
    event_title: Optional[str] = None

class ModificationRequest(BaseModel):
    document_id: str
    modifications: List[ElementModification]

class ModificationReviewItem(BaseModel):
    element_id: str
    label: str
    category: str
    replacement_type: str
    old_value: Any
    new_value: Any
    old_thumbnail: Optional[str] = None
    new_thumbnail: Optional[str] = None
    layout_warning: Optional[str] = None

class ValidationResult(BaseModel):
    is_valid: bool
    file_opens: bool
    integrity_check: bool
    modified_elements_verified: List[str]
    unselected_elements_preserved: bool
    warnings: List[str] = Field(default_factory=list)

class ModificationResponse(BaseModel):
    document_id: str
    modified_document_id: str
    modified_filename: str
    changes_count: int
    review_items: List[ModificationReviewItem]
    validation: ValidationResult
    warnings: List[str] = Field(default_factory=list)

class UploadResponse(BaseModel):
    document_id: str
    filename: str
    file_type: str
    file_size: int
    message: str
