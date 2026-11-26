from pathlib import Path
from typing import Optional, List
from fastapi import APIRouter, UploadFile, File, HTTPException, Form
from fastapi.responses import FileResponse

from backend.core.config import MAX_UPLOAD_SIZE
from backend.core.security import validate_file_signature, cleanup_old_files
from backend.models.universal_schemas import (
    DocumentStructuralModel,
    OperationPlan,
    ExecutePlanRequest,
    UniversalCommandRequest,
    SessionHistoryResponse,
)
from backend.services.universal.session_manager import UniversalSessionManager
from backend.services.universal.modifier import UniversalDocumentModifier
from backend.services.universal.ai_interpreter import UniversalAIInterpreter

router = APIRouter(prefix="/api/universal", tags=["universal"])

@router.post("/upload", response_model=DocumentStructuralModel)
async def upload_universal_document(file: UploadFile = File(...)):
    """Upload any user DOCX document to initiate an isolated, generic automation session."""
    cleanup_old_files()
    filename = file.filename or "uploaded_document.docx"
    ext = Path(filename).suffix.lower()

    if ext != ".docx":
        raise HTTPException(
            status_code=400,
            detail=f"Universal Document Automation currently supports Word (.docx) files. Received '{ext}'."
        )

    content = await file.read()
    if len(content) > MAX_UPLOAD_SIZE:
        raise HTTPException(
            status_code=413,
            detail=f"File exceeds maximum upload size of {MAX_UPLOAD_SIZE // (1024 * 1024)} MB."
        )

    is_valid, err_msg = validate_file_signature(content, ext)
    if not is_valid:
        raise HTTPException(status_code=400, detail=err_msg)

    try:
        session_id, model = UniversalSessionManager.create_session(content, filename)
        return model
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Failed to initialize document automation session: {str(e)}"
        )

@router.get("/session/{session_id}/model", response_model=DocumentStructuralModel)
async def get_session_model(session_id: str):
    """Retrieve the structural model for the current version of the active session."""
    try:
        return UniversalSessionManager.get_model(session_id)
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="Active document session not found.")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to retrieve structural model: {str(e)}")

@router.post("/session/{session_id}/command", response_model=OperationPlan)
async def interpret_universal_command(session_id: str, req: UniversalCommandRequest):
    """Interpret a natural-language or structured command and generate a previewable OperationPlan."""
    try:
        model = UniversalSessionManager.get_model(session_id)
        curr_path = UniversalSessionManager.get_current_path(session_id)
        plan = UniversalAIInterpreter.interpret_command(
            command=req.command,
            model=model,
            doc_path=curr_path,
            selected_element_ids=req.selected_element_ids,
            target_table_id=req.table_id,
        )
        return plan
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="Active document session not found.")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to interpret command: {str(e)}")

@router.post("/session/{session_id}/plan/preview", response_model=OperationPlan)
async def preview_operation_plan(session_id: str, plan: OperationPlan):
    """Calculate affected elements and generate before/after previews for an operation plan."""
    try:
        curr_path = UniversalSessionManager.get_current_path(session_id)
        modifier = UniversalDocumentModifier(curr_path)
        return modifier.preview_plan(plan)
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="Active document session not found.")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to generate plan preview: {str(e)}")

@router.post("/session/{session_id}/plan/execute", response_model=DocumentStructuralModel)
async def execute_operation_plan(session_id: str, req: ExecutePlanRequest):
    """Execute a validated operation plan, create a new version snapshot, and return the updated model."""
    plan = req.plan
    if plan.requires_confirmation and not req.confirmed:
        raise HTTPException(
            status_code=400,
            detail=plan.confirmation_message or "Confirmation required before applying destructive changes."
        )

    try:
        curr_path = UniversalSessionManager.get_current_path(session_id)
        modifier = UniversalDocumentModifier(curr_path)
        new_bytes, counts = modifier.execute_plan(plan)

        desc = plan.user_instruction or (plan.operations[0].description if plan.operations else "Document Modification")
        updated_model = UniversalSessionManager.commit_version(
            session_id=session_id,
            new_bytes=new_bytes,
            description=desc,
            affected_counts=counts,
        )
        return updated_model
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="Active document session not found.")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to execute operation plan: {str(e)}")

@router.post("/session/{session_id}/undo", response_model=DocumentStructuralModel)
async def undo_session_operation(session_id: str):
    """Undo the last committed operation and restore the prior version snapshot."""
    try:
        return UniversalSessionManager.undo(session_id)
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="Active document session not found.")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to undo: {str(e)}")

@router.post("/session/{session_id}/redo", response_model=DocumentStructuralModel)
async def redo_session_operation(session_id: str):
    """Redo the previously undone operation."""
    try:
        return UniversalSessionManager.redo(session_id)
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="Active document session not found.")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to redo: {str(e)}")

@router.get("/session/{session_id}/history", response_model=SessionHistoryResponse)
async def get_session_history(session_id: str):
    """Get the full operation history log and snapshot timeline."""
    try:
        return UniversalSessionManager.get_history(session_id)
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="Active document session not found.")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to fetch session history: {str(e)}")

@router.get("/session/{session_id}/raw")
async def get_raw_current_version(session_id: str):
    """Get the raw DOCX binary of the current working version for in-browser docx-preview rendering."""
    try:
        path = UniversalSessionManager.get_current_path(session_id)
        if not path.exists():
            raise HTTPException(status_code=404, detail="Current version document not found.")
        return FileResponse(
            path=str(path),
            media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            filename=path.name,
        )
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="Active document session not found.")

@router.get("/session/{session_id}/raw/original")
async def get_raw_original_version(session_id: str):
    """Get the raw DOCX binary of the immutable original upload for comparison preview."""
    try:
        path = UniversalSessionManager.get_original_path(session_id)
        if not path.exists():
            raise HTTPException(status_code=404, detail="Original document not found.")
        return FileResponse(
            path=str(path),
            media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            filename="original.docx",
        )
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="Active document session not found.")

@router.get("/session/{session_id}/download")
async def download_current_document(session_id: str):
    """Download the current working DOCX document."""
    try:
        path = UniversalSessionManager.get_current_path(session_id)
        meta = UniversalSessionManager.get_meta(session_id)
        original_stem = Path(meta.get("filename", "document")).stem
        curr_ver = meta.get("current_version", 0)
        export_name = f"{original_stem}_modified_v{curr_ver}.docx"

        return FileResponse(
            path=str(path),
            media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            filename=export_name,
        )
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="Active document session not found.")
