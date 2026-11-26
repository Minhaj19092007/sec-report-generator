from typing import List, Dict, Any, Optional, Union
from pydantic import BaseModel, Field

class FilterCondition(BaseModel):
    column: str  # Column name or 0-based column index as string
    operator: str = "equals"  # equals, not_equals, contains, not_contains, starts_with, ends_with, is_empty, is_not_empty, greater_than, less_than, between
    value: Optional[Any] = None
    value_to: Optional[Any] = None
    case_sensitive: bool = False

class UniversalOperation(BaseModel):
    op_id: str
    op_type: str  # table_delete_rows, table_keep_rows, table_replace_column, table_replace_all, table_edit_cell, table_add_row, table_delete_row, table_duplicate_row, table_sort, table_add_column, table_remove_column, table_rename_column, text_replace, text_edit_paragraph, text_insert_paragraph, text_delete_paragraph, image_replace, image_remove, link_edit, link_remove
    description: str
    target_element_ids: List[str] = Field(default_factory=list)
    parameters: Dict[str, Any] = Field(default_factory=dict)
    is_destructive: bool = False
    requires_confirmation: bool = False

class OperationPreviewItem(BaseModel):
    element_id: str
    element_type: str
    location: str
    before: Any
    after: Any
    warning: Optional[str] = None

class OperationPlan(BaseModel):
    plan_id: str
    session_id: str
    user_instruction: Optional[str] = None
    operations: List[UniversalOperation] = Field(default_factory=list)
    preview_items: List[OperationPreviewItem] = Field(default_factory=list)
    affected_counts: Dict[str, int] = Field(default_factory=dict)
    requires_confirmation: bool = False
    confirmation_message: Optional[str] = None
    warnings: List[str] = Field(default_factory=list)

class ExecutePlanRequest(BaseModel):
    plan: OperationPlan
    confirmed: bool = False

class TableStructure(BaseModel):
    table_id: str
    table_index: int
    location: str
    headers: List[str] = Field(default_factory=list)
    rows: List[List[str]] = Field(default_factory=list)  # Data rows (excluding header)
    all_rows: List[List[str]] = Field(default_factory=list)  # All rows including header
    row_count: int = 0
    col_count: int = 0
    has_merged_cells: bool = False

class ImageElement(BaseModel):
    image_id: str
    image_index: int
    r_id: str
    paragraph_index: Optional[int] = None
    table_index: Optional[int] = None
    location: str
    thumbnail: Optional[str] = None
    width_px: int = 0
    height_px: int = 0
    format: str = "PNG"
    caption: Optional[str] = None

class HyperlinkElement(BaseModel):
    link_id: str
    link_index: int
    text: str
    url: str
    r_id: Optional[str] = None
    location: str
    paragraph_index: Optional[int] = None

class UniversalElement(BaseModel):
    id: str
    type: str  # heading, paragraph, table, image, hyperlink, list_item, header, footer, unsupported
    parent_id: Optional[str] = None
    index: int = 0
    label: str
    content: Any
    location: str
    formatting: Optional[Dict[str, Any]] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)
    capabilities: List[str] = Field(default_factory=list)

class DocumentStructuralModel(BaseModel):
    session_id: str
    filename: str
    file_size: int
    version: int = 0
    version_id: str = "v0"
    total_elements: int = 0
    summary: Dict[str, int] = Field(default_factory=dict)
    elements: List[UniversalElement] = Field(default_factory=list)
    tables: List[TableStructure] = Field(default_factory=list)
    images: List[ImageElement] = Field(default_factory=list)
    links: List[HyperlinkElement] = Field(default_factory=list)
    can_undo: bool = False
    can_redo: bool = False

class SessionHistoryItem(BaseModel):
    version: int
    version_id: str
    description: str
    timestamp: str
    affected_counts: Dict[str, int] = Field(default_factory=dict)

class SessionHistoryResponse(BaseModel):
    session_id: str
    current_version: int
    current_version_id: str
    can_undo: bool
    can_redo: bool
    history: List[SessionHistoryItem] = Field(default_factory=list)

class UniversalCommandRequest(BaseModel):
    command: str
    selected_element_ids: Optional[List[str]] = None
    table_id: Optional[str] = None
