from pathlib import Path
from fastapi import APIRouter, UploadFile, File, HTTPException
from fastapi.responses import FileResponse

from backend.core.config import MAX_UPLOAD_SIZE
from backend.models.pdf_schemas import (
    PdfStructuralModel,
    PdfOperationPlan,
    PdfExecutePlanRequest,
    PdfCommandRequest,
    PdfSessionHistoryResponse,
)
from backend.services.pdf.session_manager import PdfSessionManager
from backend.services.pdf.modifier import PdfModifier
from backend.services.pdf.ai_interpreter import PdfAIInterpreter

router = APIRouter(prefix="/api/v1/pdf", tags=["pdf"])

@router.post("/upload", response_model=PdfStructuralModel)
async def upload_pdf_document(file: UploadFile = File(...)):
    """Upload any PDF document into an isolated Universal PDF Automation session."""
    filename = file.filename or "uploaded_document.pdf"
    ext = Path(filename).suffix.lower()

    if ext != ".pdf":
        raise HTTPException(
            status_code=400,
            detail=f"Universal PDF Automation accepts only PDF documents (.pdf). Received '{ext}'. DOCX files must be processed in the DOCX workspace.",
        )

    content = await file.read()
    if len(content) > MAX_UPLOAD_SIZE:
        raise HTTPException(
            status_code=413,
            detail=f"File exceeds maximum upload size of {MAX_UPLOAD_SIZE // (1024 * 1024)} MB.",
        )

    if not content.startswith(b"%PDF-"):
        raise HTTPException(
            status_code=400,
            detail="File signature validation failed. Uploaded file is not a valid PDF document.",
        )

    try:
        session_id, model = PdfSessionManager.create_session(content, filename)
        return model
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to initialize PDF session: {str(e)}")

@router.get("/session/{session_id}/model", response_model=PdfStructuralModel)
async def get_pdf_session_model(session_id: str):
    """Retrieve the structural model for the current working version of the active PDF session."""
    try:
        return PdfSessionManager.get_model(session_id)
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="Active PDF session not found.")
    except (ValueError, PermissionError) as pe:
        raise HTTPException(status_code=403, detail=str(pe))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to retrieve PDF model: {str(e)}")

@router.post("/session/{session_id}/command", response_model=PdfOperationPlan)
async def interpret_pdf_command(session_id: str, req: PdfCommandRequest):
    """Interpret natural-language instructions against the PDF structural model."""
    try:
        model = PdfSessionManager.get_model(session_id)
        curr_path = PdfSessionManager.get_current_path(session_id)
        plan = PdfAIInterpreter.interpret_command(
            command=req.command,
            model=model,
            pdf_path=curr_path,
            selected_pages=req.selected_page_numbers,
        )
        return plan
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="Active PDF session not found.")
    except (ValueError, PermissionError) as pe:
        raise HTTPException(status_code=403, detail=str(pe))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to interpret PDF command: {str(e)}")

@router.post("/session/{session_id}/plan/preview", response_model=PdfOperationPlan)
async def preview_pdf_operation_plan(session_id: str, plan: PdfOperationPlan):
    """Preview affected elements and calculate before/after states for proposed PDF operations."""
    try:
        curr_path = PdfSessionManager.get_current_path(session_id)
        modifier = PdfModifier(curr_path)
        return modifier.preview_plan(plan)
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="Active PDF session not found.")
    except (ValueError, PermissionError) as pe:
        raise HTTPException(status_code=403, detail=str(pe))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to preview PDF plan: {str(e)}")

@router.post("/session/{session_id}/plan/execute", response_model=PdfStructuralModel)
async def execute_pdf_operation_plan(session_id: str, req: PdfExecutePlanRequest):
    """Execute a validated PDF operation plan, create a version snapshot, and update the structural model."""
    plan = req.plan
    if plan.requires_confirmation and not req.confirmed:
        raise HTTPException(
            status_code=400,
            detail=plan.confirmation_message or "Confirmation required before applying destructive changes.",
        )

    try:
        curr_path = PdfSessionManager.get_current_path(session_id)
        modifier = PdfModifier(curr_path)
        new_bytes, counts = modifier.execute_plan(plan)

        desc = plan.user_instruction or (plan.operations[0].description if plan.operations else "PDF Modification")
        updated_model = PdfSessionManager.commit_version(
            session_id=session_id,
            new_bytes=new_bytes,
            description=desc,
            affected_counts=counts,
        )
        return updated_model
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="Active PDF session not found.")
    except (ValueError, PermissionError) as pe:
        raise HTTPException(status_code=403, detail=str(pe))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to execute PDF plan: {str(e)}")

@router.post("/session/{session_id}/undo", response_model=PdfStructuralModel)
async def undo_pdf_operation(session_id: str):
    """Revert the last committed operation and restore the previous PDF snapshot."""
    try:
        return PdfSessionManager.undo(session_id)
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="Active PDF session not found.")
    except (ValueError, PermissionError) as pe:
        raise HTTPException(status_code=403, detail=str(pe))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to undo PDF operation: {str(e)}")

@router.post("/session/{session_id}/redo", response_model=PdfStructuralModel)
async def redo_pdf_operation(session_id: str):
    """Redo the previously undone PDF operation."""
    try:
        return PdfSessionManager.redo(session_id)
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="Active PDF session not found.")
    except (ValueError, PermissionError) as pe:
        raise HTTPException(status_code=403, detail=str(pe))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to redo PDF operation: {str(e)}")

@router.get("/session/{session_id}/history", response_model=PdfSessionHistoryResponse)
async def get_pdf_session_history(session_id: str):
    """Retrieve full operation history and snapshot version timeline for the PDF session."""
    try:
        return PdfSessionManager.get_history(session_id)
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="Active PDF session not found.")
    except (ValueError, PermissionError) as pe:
        raise HTTPException(status_code=403, detail=str(pe))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to fetch PDF history: {str(e)}")

@router.get("/session/{session_id}/raw")
async def get_pdf_raw_current_version(session_id: str):
    """Stream raw PDF binary for in-browser iframe and canvas preview."""
    try:
        path = PdfSessionManager.get_current_path(session_id)
        if not path.exists():
            raise HTTPException(status_code=404, detail="Current PDF version not found.")
        return FileResponse(
            path=str(path),
            media_type="application/pdf",
            filename=path.name,
        )
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="Active PDF session not found.")
    except (ValueError, PermissionError) as pe:
        raise HTTPException(status_code=403, detail=str(pe))

@router.get("/session/{session_id}/raw/original")
async def get_pdf_raw_original_version(session_id: str):
    """Stream immutable original PDF binary for comparison."""
    try:
        path = PdfSessionManager.get_original_path(session_id)
        if not path.exists():
            raise HTTPException(status_code=404, detail="Original PDF not found.")
        return FileResponse(
            path=str(path),
            media_type="application/pdf",
            filename="original.pdf",
        )
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="Active PDF session not found.")
    except (ValueError, PermissionError) as pe:
        raise HTTPException(status_code=403, detail=str(pe))

@router.get("/session/{session_id}/download")
async def download_current_pdf(session_id: str):
    """Download the current working PDF document with attachment content-disposition."""
    try:
        path = PdfSessionManager.get_current_path(session_id)
        meta = PdfSessionManager.get_meta(session_id)
        original_stem = Path(meta.get("filename", "document")).stem
        curr_ver = meta.get("current_version", 0)
        export_name = f"{original_stem}_modified_v{curr_ver}.pdf"

        return FileResponse(
            path=str(path),
            media_type="application/pdf",
            filename=export_name,
        )
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="Active PDF session not found.")
    except (ValueError, PermissionError) as pe:
        raise HTTPException(status_code=403, detail=str(pe))
