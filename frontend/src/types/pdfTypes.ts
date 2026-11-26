export interface PdfMetadata {
  title?: string | null;
  author?: string | null;
  subject?: string | null;
  keywords?: string | null;
  creator?: string | null;
  producer?: string | null;
  creation_date?: string | null;
  modification_date?: string | null;
}

export interface PdfPageInfo {
  page_number: intNumber;
  width: number;
  height: number;
  rotation: number; // 0, 90, 180, 270
  text_char_count: number;
  text_preview: string;
  image_count: number;
  link_count: number;
}

// Helper type alias for page numbering readability
export type intNumber = number;

export interface PdfLinkInfo {
  link_id: string;
  page_number: number;
  url: string;
  rect: number[];
}

export interface PdfImageInfo {
  image_id: string;
  page_number: number;
  name: string;
  width: number;
  height: number;
  format: string;
}

export interface PdfStructuralModel {
  session_id: string;
  filename: string;
  file_size: number;
  page_count: number;
  metadata: PdfMetadata;
  pages: PdfPageInfo[];
  links: PdfLinkInfo[];
  images: PdfImageInfo[];
  version: number;
  version_id: string;
  can_undo: boolean;
  can_redo: boolean;
}

export interface PdfOperation {
  op_id: string;
  op_type: string;
  description: string;
  parameters: Record<string, any>;
  is_destructive?: boolean;
  requires_confirmation?: boolean;
}

export interface PdfOperationPreviewItem {
  element_id: string;
  element_type: string;
  location: string;
  before: any;
  after: any;
  warning?: string | null;
}

export interface PdfOperationPlan {
  plan_id: string;
  session_id: string;
  user_instruction?: string | null;
  operations: PdfOperation[];
  preview_items: PdfOperationPreviewItem[];
  affected_counts: Record<string, number>;
  requires_confirmation: boolean;
  confirmation_message?: string | null;
  warnings: string[];
}

export interface PdfExecutePlanRequest {
  plan: PdfOperationPlan;
  confirmed: boolean;
}

export interface PdfCommandRequest {
  command: string;
  selected_page_numbers?: number[];
}

export interface PdfSessionHistoryItem {
  version: number;
  version_id: string;
  description: string;
  timestamp: string;
  affected_counts: Record<string, number>;
}

export interface PdfSessionHistoryResponse {
  session_id: string;
  current_version: number;
  max_version: number;
  history: PdfSessionHistoryItem[];
  can_undo: boolean;
  can_redo: boolean;
}
