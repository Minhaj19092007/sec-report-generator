from pathlib import Path
from fastapi import APIRouter, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from backend.services.document_workspace.session_manager import create_session, get_session, get_file, get_media

router = APIRouter(prefix="/api/document-workspace", tags=["Document Workspace"])

@router.post("/upload")
async def upload_document(file: UploadFile = File(...)):
    try:
        data = await file.read()
        result = create_session(data, file.filename or "document")
        return {
            "session_id": result["session_id"],
            "filename": result["filename"],
            "model": result["model"],
            "created_at": result["created_at"],
            "version": result["version"],
        }
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=422, detail=f"Document analysis failed: {exc}")

@router.get("/session/{session_id}/model")
def get_model(session_id: str):
    try:
        return get_session(session_id)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc))

@router.get("/session/{session_id}/original")
def download_original(session_id: str):
    try:
        meta = get_session(session_id)
        return FileResponse(get_file(session_id), filename=meta["filename"])
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc))

@router.get("/session/{session_id}/media/{name}")
def get_image(session_id: str, name: str):
    try:
        path = get_media(session_id, name)
        return FileResponse(path)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
