import type {
  AnalysisResponse,
  ElementModification,
  ModificationResponse,
  PhotoGalleryItem,
  SDGGoalInfo,
  SDGRecommendationResponse,
  SDGParagraphResponse,
  DocumentStructuralModel,
  OperationPlan,
  SessionHistoryResponse,
} from '../types';

const API_BASE = '/api';

export async function uploadDocument(file: File): Promise<AnalysisResponse> {
  const formData = new FormData();
  formData.append('file', file);

  const res = await fetch(`${API_BASE}/upload`, {
    method: 'POST',
    body: formData,
  });

  if (!res.ok) {
    const errorData = await res.json().catch(() => ({ detail: 'Failed to upload document.' }));
    throw new Error(errorData.detail || 'Upload failed.');
  }

  return res.json();
}

export async function loadSampleDocument(): Promise<AnalysisResponse> {
  const res = await fetch(`${API_BASE}/sample/load`, {
    method: 'POST',
  });

  if (!res.ok) {
    const errorData = await res.json().catch(() => ({ detail: 'Failed to load sample document.' }));
    throw new Error(errorData.detail || 'Failed to load sample.');
  }

  return res.json();
}

export async function modifyDocument(
  documentId: string,
  modifications: ElementModification[]
): Promise<ModificationResponse> {
  const res = await fetch(`${API_BASE}/modify`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      document_id: documentId,
      modifications,
    }),
  });

  if (!res.ok) {
    const errorData = await res.json().catch(() => ({ detail: 'Failed to modify document.' }));
    throw new Error(errorData.detail || 'Modification failed.');
  }

  return res.json();
}

export async function uploadImage(file: File): Promise<{
  image_file_id: string;
  width: number;
  height: number;
  format: string;
  size_bytes: number;
  thumbnail: string;
}> {
  const formData = new FormData();
  formData.append('file', file);

  const res = await fetch(`${API_BASE}/upload-image`, {
    method: 'POST',
    body: formData,
  });

  if (!res.ok) {
    const errorData = await res.json().catch(() => ({ detail: 'Failed to upload image.' }));
    throw new Error(errorData.detail || 'Image upload failed.');
  }

  return res.json();
}

export async function parseCsv(file: File): Promise<{
  row_count: number;
  headers: string[];
  data: string[][];
}> {
  const formData = new FormData();
  formData.append('file', file);

  const res = await fetch(`${API_BASE}/parse-csv`, {
    method: 'POST',
    body: formData,
  });

  if (!res.ok) {
    const errorData = await res.json().catch(() => ({ detail: 'Failed to parse CSV.' }));
    throw new Error(errorData.detail || 'CSV parse failed.');
  }

  return res.json();
}

export function getRawDocumentUrl(docId: string): string {
  return `${API_BASE}/document/${docId}/raw`;
}

export function getDownloadUrl(docId: string): string {
  return `${API_BASE}/document/${docId}/download`;
}

export function getDownloadPdfUrl(docId: string): string {
  return `${API_BASE}/document/${docId}/download-pdf`;
}

export async function uploadGalleryPhotos(files: File[], startOrder: number = 0): Promise<PhotoGalleryItem[]> {
  const formData = new FormData();
  for (const f of files) {
    formData.append('files', f);
    formData.append('photos', f);
  }
  formData.append('start_order', String(startOrder));

  const res = await fetch(`${API_BASE}/gallery/upload-photos`, {
    method: 'POST',
    body: formData,
  });

  if (!res.ok) {
    const errorData = await res.json().catch(() => ({ detail: 'Failed to process gallery photos.' }));
    throw new Error(errorData.detail || 'Photo upload failed.');
  }

  return res.json();
}

export const getSdgGoals = getOfficialSdgsList;
export const getSdgRecommendations = recommendSdgs;
export const getDownloadDocxUrl = getDownloadUrl;
export const parseCsvFile = parseCsv;

export async function fetchRawDocument(docId: string): Promise<Blob> {
  const res = await fetch(getRawDocumentUrl(docId));
  if (!res.ok) throw new Error('Failed to fetch raw document.');
  return res.blob();
}

export async function getOfficialSdgsList(): Promise<SDGGoalInfo[]> {
  let res = await fetch(`${API_BASE}/sdg/goals`);
  if (!res.ok) {
    res = await fetch(`${API_BASE}/sdg/list`);
  }
  if (!res.ok) {
    const errorData = await res.json().catch(() => ({ detail: 'Failed to fetch SDG list.' }));
    throw new Error(errorData.detail || 'Failed to fetch SDGs.');
  }
  return res.json();
}

export async function recommendSdgs(eventTitle: string, description?: string): Promise<SDGRecommendationResponse> {
  const formData = new FormData();
  formData.append('event_title', eventTitle);
  if (description) {
    formData.append('description', description);
  }

  const res = await fetch(`${API_BASE}/sdg/recommend`, {
    method: 'POST',
    body: formData,
  });

  if (!res.ok) {
    const errorData = await res.json().catch(() => ({ detail: 'Failed to get SDG recommendations.' }));
    throw new Error(errorData.detail || 'SDG recommendations failed.');
  }

  return res.json();
}

export async function generateSdgParagraph(
  eventTitle: string,
  selectedSdgs: number[],
  description?: string
): Promise<SDGParagraphResponse> {
  const res = await fetch(`${API_BASE}/sdg/generate-paragraph`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      event_title: eventTitle,
      selected_sdg_numbers: selectedSdgs,
      description,
    }),
  });

  if (!res.ok) {
    const errorData = await res.json().catch(() => ({ detail: 'Failed to generate contextual paragraph.' }));
    throw new Error(errorData.detail || 'Paragraph generation failed.');
  }

  return res.json();
}

// ==========================================
// UNIVERSAL DOCUMENT AUTOMATION PLATFORM API
// ==========================================

export async function uploadUniversalDocument(file: File): Promise<DocumentStructuralModel> {
  const formData = new FormData();
  formData.append('file', file);

  const res = await fetch(`${API_BASE}/universal/upload`, {
    method: 'POST',
    body: formData,
  });

  if (!res.ok) {
    const errorData = await res.json().catch(() => ({ detail: 'Failed to upload document.' }));
    throw new Error(errorData.detail || 'Upload failed.');
  }

  return res.json();
}

export async function getSessionModel(sessionId: string): Promise<DocumentStructuralModel> {
  const res = await fetch(`${API_BASE}/universal/session/${sessionId}/model`);
  if (!res.ok) {
    const errorData = await res.json().catch(() => ({ detail: 'Failed to retrieve structural model.' }));
    throw new Error(errorData.detail || 'Failed to retrieve model.');
  }
  return res.json();
}

export async function interpretUniversalCommand(
  sessionId: string,
  command: string,
  selectedElementIds?: string[],
  tableId?: string
): Promise<OperationPlan> {
  const res = await fetch(`${API_BASE}/universal/session/${sessionId}/command`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      command,
      selected_element_ids: selectedElementIds,
      table_id: tableId,
    }),
  });

  if (!res.ok) {
    const errorData = await res.json().catch(() => ({ detail: 'Failed to interpret command.' }));
    throw new Error(errorData.detail || 'Command interpretation failed.');
  }

  return res.json();
}

export async function previewOperationPlan(
  sessionId: string,
  plan: OperationPlan
): Promise<OperationPlan> {
  const res = await fetch(`${API_BASE}/universal/session/${sessionId}/plan/preview`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(plan),
  });

  if (!res.ok) {
    const errorData = await res.json().catch(() => ({ detail: 'Failed to preview plan.' }));
    throw new Error(errorData.detail || 'Plan preview failed.');
  }

  return res.json();
}

export async function executeOperationPlan(
  sessionId: string,
  plan: OperationPlan,
  confirmed: boolean = false
): Promise<DocumentStructuralModel> {
  const res = await fetch(`${API_BASE}/universal/session/${sessionId}/plan/execute`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      plan,
      confirmed,
    }),
  });

  if (!res.ok) {
    const errorData = await res.json().catch(() => ({ detail: 'Failed to execute plan.' }));
    throw new Error(errorData.detail || 'Plan execution failed.');
  }

  return res.json();
}

export async function undoUniversalOperation(sessionId: string): Promise<DocumentStructuralModel> {
  const res = await fetch(`${API_BASE}/universal/session/${sessionId}/undo`, {
    method: 'POST',
  });

  if (!res.ok) {
    const errorData = await res.json().catch(() => ({ detail: 'Failed to undo operation.' }));
    throw new Error(errorData.detail || 'Undo failed.');
  }

  return res.json();
}

export async function redoUniversalOperation(sessionId: string): Promise<DocumentStructuralModel> {
  const res = await fetch(`${API_BASE}/universal/session/${sessionId}/redo`, {
    method: 'POST',
  });

  if (!res.ok) {
    const errorData = await res.json().catch(() => ({ detail: 'Failed to redo operation.' }));
    throw new Error(errorData.detail || 'Redo failed.');
  }

  return res.json();
}

export async function getUniversalHistory(sessionId: string): Promise<SessionHistoryResponse> {
  const res = await fetch(`${API_BASE}/universal/session/${sessionId}/history`);
  if (!res.ok) {
    const errorData = await res.json().catch(() => ({ detail: 'Failed to fetch history.' }));
    throw new Error(errorData.detail || 'History request failed.');
  }
  return res.json();
}

export function getUniversalRawDocxUrl(sessionId: string): string {
  return `${API_BASE}/universal/session/${sessionId}/raw`;
}

export function getUniversalOriginalDocxUrl(sessionId: string): string {
  return `${API_BASE}/universal/session/${sessionId}/raw/original`;
}

export function getUniversalDownloadUrl(sessionId: string): string {
  return `${API_BASE}/universal/session/${sessionId}/download`;
}
