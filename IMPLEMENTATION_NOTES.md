# DocuAutomate AI — Phase 1 isolated implementation patch

## What this patch adds
- New isolated API namespace: `/api/document-workspace`
- Unified upload for `.pdf`, `.docx`, and `.doc` (legacy DOC requires Windows + Microsoft Word COM).
- New session namespace: `document_workspace_sessions/dw_*`; existing `sessions/`, `pdf_sessions/` and Event Report paths are not used.
- DOCX body-order extraction for paragraphs, headings and tables; embedded image relationship inventory and media extraction.
- PDF text extraction using pypdf; optional PyMuPDF embedded-image extraction with page bounding boxes; optional OCR for image-only pages when both PyMuPDF and Tesseract executable are available.
- Synthetic tests only; no protected sample report or Event Report modules are referenced by the tests.

## Exact integration (additive only)
In `backend/main.py`, add:
```python
from backend.routers.document_workspace import router as document_workspace_router
```
Then add:
```python
app.include_router(document_workspace_router)
```
Do not alter or reorder existing imports, routers, or application behavior.

## Dependencies
The existing project already includes FastAPI, python-docx, pypdf, Pillow and python-multipart according to the architecture audit. Install only missing optional packages from `backend/requirements-document-workspace.txt` if PDF image extraction/OCR is needed. Tesseract itself is a separate Windows executable and must be installed/configured for OCR.

## Run isolated tests
From project root:
```powershell
python -m pytest backend/tests/test_document_workspace_observer.py -q
```

## Important limits in this first slice
- No document editing is enabled yet. This phase is observation/session foundation only.
- DOCX headers/footers, floating shapes, text boxes, SmartArt and exact drawing anchors are not fully indexed.
- PDF text extraction preserves extracted line order, not exact visual reading order for complex multi-column layouts.
- PDF image extraction requires PyMuPDF. Some vector graphics are not embedded raster images and are not represented as images.
- OCR is best-effort and requires the Tesseract binary. The API returns warnings rather than claiming complete extraction.
- The original upload is preserved and exposed as a download. No mutation route exists in this phase.
