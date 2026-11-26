import os
import uuid
import shutil
import csv
import io
from pathlib import Path
from typing import Optional, List
from fastapi import APIRouter, UploadFile, File, HTTPException, Form
from fastapi.responses import FileResponse, Response
from PIL import Image

from backend.core.config import (
    UPLOAD_DIR,
    PROCESSED_DIR,
    SAMPLE_DIR,
    MAX_UPLOAD_SIZE,
)
from backend.core.security import (
    validate_file_signature,
    generate_secure_file_path,
    cleanup_old_files,
    sanitize_filename,
)
from backend.models.schemas import (
    AnalysisResponse,
    ModificationRequest,
    ModificationResponse,
    UploadResponse,
    PhotoGalleryItem,
    SDGGoalInfo,
    SDGRecommendationResponse,
    SDGParagraphRequest,
    SDGParagraphResponse,
)
from backend.services.analyzer import analyze_document
from backend.services.modifier import modify_docx
from backend.services.converter import convert_docx_to_pdf
from backend.services.gallery_service import process_multiple_gallery_photos
from backend.services.sdg_service import (
    get_official_sdgs_list,
    recommend_sdgs_for_event,
    generate_sdg_paragraph,
)

router = APIRouter(prefix="/api", tags=["documents"])

# In-memory document lookup mapping: doc_id -> Path
DOC_STORE = {}

@router.post("/upload", response_model=AnalysisResponse)
async def upload_document(file: UploadFile = File(...)):
    """Upload and analyze a DOCX or PDF event report."""
    cleanup_old_files()
    filename = file.filename or "uploaded_document.docx"
    ext = Path(filename).suffix.lower()
    
    if ext not in [".docx", ".pdf"]:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file format '{ext}'. Please upload a Word (.docx) or PDF (.pdf) file."
        )

    # Read content and check size limit
    content = await file.read()
    if len(content) > MAX_UPLOAD_SIZE:
        raise HTTPException(
            status_code=413,
            detail=f"File exceeds maximum upload size of {MAX_UPLOAD_SIZE // (1024 * 1024)} MB."
        )

    # Validate signature (magic bytes and structure)
    is_valid, err_msg = validate_file_signature(content, ext)
    if not is_valid:
        raise HTTPException(status_code=400, detail=err_msg)

    # Save to secure temporary directory
    doc_id, secure_path = generate_secure_file_path(filename, UPLOAD_DIR)
    secure_path.write_bytes(content)
    DOC_STORE[doc_id] = secure_path

    try:
        analysis = analyze_document(secure_path, doc_id, filename)
        return analysis
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Failed to analyze document structure: {str(e)}"
        )

@router.post("/sample/load", response_model=AnalysisResponse)
async def load_sample_document():
    """Load and analyze the official Saveetha Engineering College sample report."""
    sample_files = list(SAMPLE_DIR.glob("*.docx"))
    if not sample_files:
        raise HTTPException(
            status_code=404,
            detail="Official sample report not found in the server workspace."
        )
    
    sample_path = sample_files[0]
    filename = sample_path.name
    doc_id, secure_path = generate_secure_file_path(filename, UPLOAD_DIR)
    shutil.copyfile(str(sample_path), str(secure_path))
    DOC_STORE[doc_id] = secure_path

    try:
        analysis = analyze_document(secure_path, doc_id, filename)
        return analysis
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Failed to analyze sample report: {str(e)}"
        )

@router.post("/modify", response_model=ModificationResponse)
async def modify_document(req: ModificationRequest):
    """Apply selective modifications to the document."""
    doc_id = req.document_id
    doc_path = DOC_STORE.get(doc_id)
    
    if not doc_path or not doc_path.exists():
        # Check upload dir
        matches = list(UPLOAD_DIR.glob(f"{doc_id}_*"))
        if matches:
            doc_path = matches[0]
            DOC_STORE[doc_id] = doc_path
        else:
            raise HTTPException(
                status_code=404,
                detail="Active document session not found. Please upload the document again."
            )

    if doc_path.suffix.lower() != ".docx":
        raise HTTPException(
            status_code=400,
            detail="Direct modification is currently supported for DOCX files. For PDF, please provide the DOCX source."
        )

    try:
        mod_response = modify_docx(doc_path, req.modifications, doc_path.name)
        # Store modified path in lookup
        DOC_STORE[mod_response.modified_document_id] = PROCESSED_DIR / mod_response.modified_filename
        return mod_response
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Document modification failed: {str(e)}"
        )

@router.get("/document/{doc_id}/raw")
async def get_raw_document(doc_id: str):
    """Get raw docx binary for in-browser docx-preview rendering."""
    doc_path = DOC_STORE.get(doc_id)
    if not doc_path or not doc_path.exists():
        matches = list(UPLOAD_DIR.glob(f"{doc_id}_*")) + list(PROCESSED_DIR.glob(f"modified_{doc_id}_*"))
        if matches:
            doc_path = matches[0]
        else:
            raise HTTPException(status_code=404, detail="Document not found.")

    return FileResponse(
        path=str(doc_path),
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        filename=doc_path.name,
    )

@router.get("/document/{doc_id}/download")
async def download_docx(doc_id: str):
    """Download the modified Word (.docx) document."""
    doc_path = DOC_STORE.get(doc_id)
    if not doc_path or not doc_path.exists():
        matches = list(PROCESSED_DIR.glob(f"modified_{doc_id}_*"))
        if matches:
            doc_path = matches[0]
        else:
            raise HTTPException(status_code=404, detail="Modified document not found.")

    return FileResponse(
        path=str(doc_path),
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        filename="event_report_updated.docx",
    )

@router.get("/document/{doc_id}/download-pdf")
async def download_pdf(doc_id: str):
    """Convert modified DOCX and download as PDF."""
    doc_path = DOC_STORE.get(doc_id)
    if not doc_path or not doc_path.exists():
        matches = list(PROCESSED_DIR.glob(f"modified_{doc_id}_*"))
        if matches:
            doc_path = matches[0]
        else:
            raise HTTPException(status_code=404, detail="Modified document not found.")

    success, pdf_path, message = convert_docx_to_pdf(doc_path)
    if not success or not pdf_path or not pdf_path.exists():
        raise HTTPException(
            status_code=501,
            detail=message
        )

    return FileResponse(
        path=str(pdf_path),
        media_type="application/pdf",
        filename="event_report_updated.pdf",
    )

@router.post("/upload-image")
async def upload_image(file: UploadFile = File(...)):
    """Upload an image file for logo or photograph replacement, preserving original bytes and format."""
    contents = await file.read()
    try:
        im = Image.open(io.BytesIO(contents))
        if im.format not in ["PNG", "JPEG", "JPG"]:
            raise HTTPException(status_code=400, detail="Only PNG, JPG, and JPEG images are supported.")
        
        # Save exact original image bytes in PROCESSED_DIR with unique identifier
        clean_name = sanitize_filename(file.filename or "image.png")
        file_id = f"img_{uuid.uuid4().hex}_{clean_name}"
        save_path = PROCESSED_DIR / file_id
        save_path.write_bytes(contents)

        # Generate lightweight thumbnail for UI preview ONLY (original bytes remain untouched on disk)
        thumb_im = im.copy()
        thumb_im.thumbnail((180, 180))
        buf = io.BytesIO()
        thumb_im.save(buf, format="PNG")
        import base64
        b64 = base64.b64encode(buf.getvalue()).decode("utf-8")

        return {
            "image_file_id": file_id,
            "width": im.width,
            "height": im.height,
            "format": im.format,
            "size_bytes": len(contents),
            "thumbnail": f"data:image/png;base64,{b64}",
        }
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Invalid image file: {str(e)}")

@router.post("/parse-csv")
async def parse_csv_table(file: UploadFile = File(...)):
    """Parse CSV file for table bulk update, preserving register numbers as strings."""
    contents = await file.read()
    try:
        text = contents.decode("utf-8-sig")  # handles potential BOM
        reader = csv.reader(io.StringIO(text))
        rows = list(reader)
        if not rows:
            raise HTTPException(status_code=400, detail="CSV file is empty.")
        
        # Strip whitespace from each cell, preserving strings
        cleaned_rows = [[cell.strip() for cell in row] for row in rows if any(cell.strip() for cell in row)]
        return {
            "row_count": len(cleaned_rows),
            "headers": cleaned_rows[0] if cleaned_rows else [],
            "data": cleaned_rows,
        }
    except UnicodeDecodeError:
        raise HTTPException(status_code=400, detail="CSV must be UTF-8 encoded.")
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Failed to parse CSV: {str(e)}")

# ============================================================================
# FEATURE 1: ANNEXURE 4 GALLERY PHOTO UPLOAD ROUTE
# ============================================================================
@router.post("/gallery/upload-photos", response_model=List[PhotoGalleryItem])
async def upload_gallery_photos(
    files: Optional[List[UploadFile]] = File(None),
    photos: Optional[List[UploadFile]] = File(None),
    start_order: int = 0
):
    """
    Upload one or more photographs for the Annexure 4 vertical gallery.
    Preserves original high-resolution bytes, checks file size safeguards,
    handles EXIF orientation, and generates lightweight previews.
    """
    all_files: List[UploadFile] = []
    if files:
        all_files.extend(files)
    if photos:
        all_files.extend(photos)

    if not all_files:
        raise HTTPException(status_code=400, detail="No files uploaded.")

    try:
        items = await process_multiple_gallery_photos(all_files, start_order=start_order)
        return items
    except HTTPException as he:
        raise he
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to process gallery photos: {str(e)}")

# ============================================================================
# FEATURE 2: ANNEXURE 7 AI SDG ROUTES
# ============================================================================
@router.get("/sdg/goals", response_model=List[SDGGoalInfo])
async def list_official_sdgs():
    """Return all 17 official United Nations Sustainable Development Goals with metadata."""
    return get_official_sdgs_list()

@router.post("/sdg/recommend", response_model=SDGRecommendationResponse)
async def get_sdg_recommendations(
    event_title: str = Form(...),
    description: Optional[str] = Form(None)
):
    """
    Recommend relevant SDGs for the confirmed event title and optional description.
    Uses Gemini AI if configured; otherwise gracefully uses the deterministic engine.
    """
    if not event_title or not event_title.strip():
        raise HTTPException(status_code=400, detail="Event title is required for SDG recommendation.")

    try:
        return recommend_sdgs_for_event(event_title.strip(), description)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"SDG recommendation failed: {str(e)}")

@router.post("/sdg/generate-paragraph", response_model=SDGParagraphResponse)
async def generate_sdg_contextual_paragraph(req: SDGParagraphRequest):
    """Generate or regenerate a formal contextual explanation paragraph for the selected SDGs."""
    if not req.event_title or not req.event_title.strip():
        raise HTTPException(status_code=400, detail="Event title is required to generate explanation paragraph.")
    if not req.selected_sdg_numbers:
        raise HTTPException(status_code=400, detail="At least one SDG must be selected.")

    try:
        return generate_sdg_paragraph(
            event_title=req.event_title.strip(),
            selected_sdgs=req.selected_sdg_numbers,
            description=req.description
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Paragraph generation failed: {str(e)}")
