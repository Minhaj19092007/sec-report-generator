export interface SourceLocation {
  part_type: string;
  section_index: number;
  paragraph_index?: number | null;
  table_index?: number | null;
  row_index?: number | null;
  col_index?: number | null;
  cell_paragraph_index?: number | null;
  textbox_id?: string | null;
  xpath?: string | null;
  readable_location: string;
}

export interface FormattingMetadata {
  is_bold: boolean;
  is_italic: boolean;
  is_underline: boolean;
  font_name?: string | null;
  font_size_pt?: number | null;
  color_rgb?: string | null;
  highlight?: string | null;
  style_name?: string | null;
  alignment?: string | null;
  list_level?: number | null;
  list_num_id?: number | null;
  is_hyperlink: boolean;
  hyperlink_target?: string | null;
  hyperlink_r_id?: string | null;
}

export interface ExtractedSegment {
  segment_id: string;
  source_location: SourceLocation;
  raw_text: string;
  normalized_text: string;
  formatting: FormattingMetadata;
  runs: Array<Record<string, any>>;
  element_type: string;
  is_empty: boolean;
}

export interface ExtractionDiagnostics {
  total_paragraphs_discovered: number;
  text_bearing_paragraphs: number;
  total_segments_extracted: number;
  tables_count: number;
  table_rows_count: number;
  table_cells_count: number;
  nested_tables_count: number;
  headers_count: number;
  footers_count: number;
  textboxes_count: number;
  hyperlinks_count: number;
  footnotes_count: number;
  unsupported_elements: Array<Record<string, any>>;
  warnings: string[];
  extraction_status: 'SUCCESS' | 'PARTIAL' | 'FAILED';
  coverage_summary: string;
}

export interface DocumentElement {
  id: string;
  category: string;
  label: string;
  current_value: any;
  current_thumbnail?: string | null;
  location: string;
  element_ref: Record<string, any>;
  replacement_type: 'text' | 'textarea' | 'date' | 'image' | 'url' | 'table';
  is_editable: boolean;
  confidence: 'high' | 'medium' | 'low' | 'Needs confirmation';
  confidence_reason?: string | null;
  confirmation_prompt?: string | null;
  table_metadata?: {
    headers: string[];
    row_count: number;
    col_count?: number;
  } | null;
  image_metadata?: {
    width: number;
    height: number;
    format: string;
    size_bytes: number;
    aspect_ratio: number;
    is_first_logo?: boolean;
    is_last_logo?: boolean;
  } | null;
  source_segment_id?: string | null;
  source_location?: SourceLocation | null;
  formatting_metadata?: Record<string, any> | null;
}

export interface AnalysisSummary {
  total_elements: number;
  editable_elements: number;
  images_count: number;
  tables_count: number;
  links_count: number;
  needs_confirmation_count: number;
}

export interface AnalysisResponse {
  document_id: string;
  filename: string;
  file_type: 'docx' | 'pdf';
  file_size: number;
  summary: AnalysisSummary;
  categories: string[];
  elements: DocumentElement[];
  unsupported_notes?: string[] | null;
  extracted_segments?: ExtractedSegment[];
  diagnostics?: ExtractionDiagnostics | null;
  unclassified_elements?: DocumentElement[];
}

export interface PhotoGalleryItem {
  image_file_id: string;
  filename?: string;
  width?: number;
  height?: number;
  size_bytes?: number;
  thumbnail?: string;
  caption?: string;
  order: number;
}

export interface SDGGoalInfo {
  number: number;
  name: string;
  short_name: string;
  color_hex: string;
  icon_path: string;
  description: string;
}

export interface SDGRecommendationItem {
  number: number;
  name: string;
  relevance_score: number;
  confidence: string;
  reason: string;
  selected_by_default?: boolean;
}

export interface SDGRecommendationResponse {
  event_title: string;
  provider: string;
  is_fallback: boolean;
  provider_message: string;
  recommendations: SDGRecommendationItem[];
  suggested_paragraph: string;
}

export interface SDGParagraphResponse {
  paragraph: string;
  provider: string;
  is_fallback: boolean;
}

export interface ElementModification {
  element_id: string;
  replacement_type: string;
  text_value?: string | null;
  date_value?: string | null;
  url_value?: string | null;
  table_value?: any[][] | null;
  image_file_id?: string | null;
  image_base64?: string | null;
  image_mode?: 'preserve_aspect' | 'preserve_dimensions' | 'fit';
  confirmed?: boolean;
  gallery_photos?: PhotoGalleryItem[] | null;
  selected_sdgs?: number[] | null;
  sdg_paragraph?: string | null;
  event_title?: string | null;
}

export interface ModificationReviewItem {
  element_id: string;
  label: string;
  category: string;
  replacement_type: string;
  old_value: any;
  new_value: any;
  old_thumbnail?: string | null;
  new_thumbnail?: string | null;
  layout_warning?: string | null;
}

export interface ValidationResult {
  is_valid: boolean;
  file_opens: boolean;
  integrity_check: boolean;
  modified_elements_verified: string[];
  unselected_elements_preserved: boolean;
  warnings: string[];
}

export interface ModificationResponse {
  document_id: string;
  modified_document_id: string;
  modified_filename: string;
  changes_count: number;
  review_items: ModificationReviewItem[];
  validation: ValidationResult;
  warnings: string[];
}

// ==========================================
// UNIVERSAL DOCUMENT AUTOMATION PLATFORM TYPES
// ==========================================

export interface UniversalElement {
  id: string;
  type: string;
  parent_id?: string | null;
  index: number;
  label: string;
  content: any;
  location: string;
  formatting?: Record<string, any> | null;
  metadata: Record<string, any>;
  capabilities: string[];
}

export interface TableStructure {
  table_id: string;
  table_index: number;
  location: string;
  headers: string[];
  rows: string[][];
  all_rows: string[][];
  row_count: number;
  col_count: number;
  has_merged_cells: boolean;
}

export interface ImageElement {
  image_id: string;
  image_index: number;
  r_id: string;
  paragraph_index?: number | null;
  table_index?: number | null;
  location: string;
  thumbnail?: string | null;
  width_px: number;
  height_px: number;
  format: string;
  caption?: string | null;
}

export interface HyperlinkElement {
  link_id: string;
  link_index: number;
  text: string;
  url: string;
  r_id?: string | null;
  location: string;
  paragraph_index?: number | null;
}

export interface DocumentStructuralModel {
  session_id: string;
  filename: string;
  file_size: number;
  version: number;
  version_id: string;
  total_elements: number;
  summary: Record<string, number>;
  elements: UniversalElement[];
  tables: TableStructure[];
  images: ImageElement[];
  links: HyperlinkElement[];
  can_undo: boolean;
  can_redo: boolean;
}

export interface OperationPreviewItem {
  element_id: string;
  element_type: string;
  location: string;
  before: any;
  after: any;
  warning?: string | null;
}

export interface UniversalOperation {
  op_id: string;
  op_type: string;
  description: string;
  target_element_ids?: string[];
  parameters?: Record<string, any>;
  is_destructive?: boolean;
  requires_confirmation?: boolean;
}

export interface OperationPlan {
  plan_id: string;
  session_id: string;
  user_instruction?: string | null;
  operations: UniversalOperation[];
  preview_items: OperationPreviewItem[];
  affected_counts: Record<string, number>;
  requires_confirmation: boolean;
  confirmation_message?: string | null;
  warnings: string[];
}

export interface SessionHistoryItem {
  version: number;
  version_id: string;
  description: string;
  timestamp: string;
  affected_counts: Record<string, number>;
}

export interface SessionHistoryResponse {
  session_id: string;
  current_version: number;
  current_version_id: string;
  can_undo: boolean;
  can_redo: boolean;
  history: SessionHistoryItem[];
}
