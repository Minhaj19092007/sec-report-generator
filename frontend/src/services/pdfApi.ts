import type {
  PdfStructuralModel,
  PdfOperationPlan,
  PdfExecutePlanRequest,
  PdfCommandRequest,
  PdfSessionHistoryResponse,
} from '../types/pdfTypes';

const PDF_API_BASE = '/api/v1/pdf';

async function handleResponse<T>(res: Response, defaultError: string): Promise<T> {
  if (!res.ok) {
    const errorData = await res.json().catch(() => ({ detail: defaultError }));
    const msg = typeof errorData.detail === 'string' ? errorData.detail : defaultError;
    throw new Error(msg);
  }
  return res.json();
}

export async function uploadPdfDocument(file: File): Promise<PdfStructuralModel> {
  const formData = new FormData();
  formData.append('file', file);

  const res = await fetch(`${PDF_API_BASE}/upload`, {
    method: 'POST',
    body: formData,
  });

  return handleResponse<PdfStructuralModel>(res, 'Failed to upload PDF document.');
}

export async function getPdfStructuralModel(sessionId: string): Promise<PdfStructuralModel> {
  const res = await fetch(`${PDF_API_BASE}/session/${sessionId}/model`);
  return handleResponse<PdfStructuralModel>(res, 'Failed to retrieve PDF model.');
}

export async function interpretPdfCommand(
  sessionId: string,
  request: PdfCommandRequest
): Promise<PdfOperationPlan> {
  const res = await fetch(`${PDF_API_BASE}/session/${sessionId}/command`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(request),
  });

  return handleResponse<PdfOperationPlan>(res, 'Failed to interpret PDF AI command.');
}

export async function previewPdfPlan(
  sessionId: string,
  plan: PdfOperationPlan
): Promise<PdfOperationPlan> {
  const res = await fetch(`${PDF_API_BASE}/session/${sessionId}/plan/preview`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(plan),
  });

  return handleResponse<PdfOperationPlan>(res, 'Failed to generate PDF operation preview.');
}

export async function executePdfPlan(
  sessionId: string,
  request: PdfExecutePlanRequest
): Promise<PdfStructuralModel> {
  const res = await fetch(`${PDF_API_BASE}/session/${sessionId}/plan/execute`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(request),
  });

  return handleResponse<PdfStructuralModel>(res, 'Failed to execute PDF operations.');
}

export async function undoPdf(sessionId: string): Promise<PdfStructuralModel> {
  const res = await fetch(`${PDF_API_BASE}/session/${sessionId}/undo`, {
    method: 'POST',
  });

  return handleResponse<PdfStructuralModel>(res, 'Failed to undo PDF change.');
}

export async function redoPdf(sessionId: string): Promise<PdfStructuralModel> {
  const res = await fetch(`${PDF_API_BASE}/session/${sessionId}/redo`, {
    method: 'POST',
  });

  return handleResponse<PdfStructuralModel>(res, 'Failed to redo PDF change.');
}

export async function getPdfHistory(sessionId: string): Promise<PdfSessionHistoryResponse> {
  const res = await fetch(`${PDF_API_BASE}/session/${sessionId}/history`);
  return handleResponse<PdfSessionHistoryResponse>(res, 'Failed to fetch PDF version history.');
}

export function getPdfRawUrl(sessionId: string, cacheBuster?: string | number): string {
  const cb = cacheBuster !== undefined ? cacheBuster : Date.now();
  return `${PDF_API_BASE}/session/${sessionId}/raw?t=${cb}`;
}

export function getPdfOriginalRawUrl(sessionId: string): string {
  return `${PDF_API_BASE}/session/${sessionId}/raw/original`;
}

export function getPdfDownloadUrl(sessionId: string): string {
  return `${PDF_API_BASE}/session/${sessionId}/download`;
}
