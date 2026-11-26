from __future__ import annotations
import json, shutil, uuid
from datetime import datetime, timezone
from pathlib import Path
from backend.core.config import BASE_DIR
from backend.services.document_workspace.observer import analyse_document

WORKSPACE_DIR = BASE_DIR / "document_workspace_sessions"
WORKSPACE_DIR.mkdir(parents=True, exist_ok=True)
MAX_BYTES = 50 * 1024 * 1024
ALLOWED = {".pdf", ".docx", ".doc"}

def create_session(data: bytes, filename: str) -> dict:
    ext = Path(filename).suffix.lower()
    if ext not in ALLOWED:
        raise ValueError("Only PDF, DOCX and DOC files are supported.")
    if not data or len(data) > MAX_BYTES:
        raise ValueError("File is empty or exceeds the 50 MB upload limit.")
    if ext == ".pdf" and not data.startswith(b"%PDF-"):
        raise ValueError("The uploaded file does not have a valid PDF signature.")
    if ext in {".docx", ".doc"} and not data.startswith((b"PK\x03\x04", b"\xd0\xcf\x11\xe0")):
        raise ValueError("The uploaded file does not have a valid DOC/DOCX signature.")

    sid = f"dw_{uuid.uuid4().hex[:14]}"
    folder = WORKSPACE_DIR / sid
    folder.mkdir(parents=True)
    safe_name = Path(filename).name.replace("/", "_").replace("\\", "_")
    original = folder / f"original{ext}"
    original.write_bytes(data)
    (folder / "media").mkdir()
    model = analyse_document(original, folder, safe_name)
    metadata = {
        "session_id": sid, "filename": safe_name, "original": original.name,
        "created_at": datetime.now(timezone.utc).isoformat(), "version": 0,
        "model": model,
    }
    (folder / "session.json").write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8")
    return metadata

def get_session(session_id: str) -> dict:
    if not session_id.startswith("dw_") or any(c not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-" for c in session_id):
        raise FileNotFoundError("Invalid session id.")
    folder = WORKSPACE_DIR / session_id
    meta = folder / "session.json"
    if not meta.is_file():
        raise FileNotFoundError("Document workspace session not found.")
    return json.loads(meta.read_text(encoding="utf-8"))

def get_file(session_id: str) -> Path:
    meta = get_session(session_id)
    path = (WORKSPACE_DIR / session_id / meta["original"]).resolve()
    if path.parent != (WORKSPACE_DIR / session_id).resolve() or not path.is_file():
        raise FileNotFoundError("Original document not found.")
    return path

def get_media(session_id: str, name: str) -> Path:
    if Path(name).name != name:
        raise FileNotFoundError("Invalid media name.")
    path = WORKSPACE_DIR / session_id / "media" / name
    if not path.is_file():
        raise FileNotFoundError("Media item not found.")
    return path
