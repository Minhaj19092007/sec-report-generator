from typing import List, Dict, Any, Optional
from pydantic import BaseModel, Field

class PdfMetadata(BaseModel):
    title: Optional[str] = None
    author: Optional[str] = None
    subject: Optional[str] = None
    keywords: Optional[str] = None
    creator: Optional[str] = None
    producer: Optional[str] = None
    creation_date: Optional[str] = None
    modification_date: Optional[str] = None

class PdfPageInfo(BaseModel):
    page_number: int  # 1-based indexing for display
    width: float
    height: float
    rotation: int  # 0, 90, 180, 270
    text_char_count: int
    text_preview: str
    image_count: int
    link_count: int

class PdfLinkInfo(BaseModel):
    link_id: str
    page_number: int
    url: str
    rect: List[float] = []

class PdfImageInfo(BaseModel):
    image_id: str
    page_number: int
    name: str
    width: int = 0
    height: int = 0
    format: str = "UNKNOWN"

class PdfStructuralModel(BaseModel):
    session_id: str
    filename: str
    file_size: int
    page_count: int
    metadata: PdfMetadata = Field(default_factory=PdfMetadata)
    pages: List[PdfPageInfo] = []
    links: List[PdfLinkInfo] = []
    images: List[PdfImageInfo] = []
    version: int = 0
    version_id: str = "v0"
    can_undo: bool = False
    can_redo: bool = False

class PdfOperation(BaseModel):
    op_id: str
    op_type: str
    description: str = ""
    parameters: Dict[str, Any] = {}
    is_destructive: bool = False
    requires_confirmation: bool = False

class PdfOperationPreviewItem(BaseModel):
    element_id: str
    element_type: str
    location: str
    before: Any
    after: Any
    warning: Optional[str] = None

class PdfOperationPlan(BaseModel):
    plan_id: str
    session_id: str
    user_instruction: Optional[str] = None
    operations: List[PdfOperation] = []
    preview_items: List[PdfOperationPreviewItem] = []
    affected_counts: Dict[str, int] = {}
    requires_confirmation: bool = False
    confirmation_message: Optional[str] = None
    warnings: List[str] = []

class PdfExecutePlanRequest(BaseModel):
    plan: PdfOperationPlan
    confirmed: bool = False

class PdfCommandRequest(BaseModel):
    command: str
    selected_page_numbers: Optional[List[int]] = None

class PdfSessionHistoryItem(BaseModel):
    version: int
    version_id: str
    description: str
    timestamp: str
    affected_counts: Dict[str, int] = {}

class PdfSessionHistoryResponse(BaseModel):
    session_id: str
    current_version: int
    max_version: int
    history: List[PdfSessionHistoryItem] = []
    can_undo: bool
    can_redo: bool
