import json
import shutil
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Any, Optional, Tuple, List

from backend.core.config import SESSIONS_DIR
from backend.models.universal_schemas import (
    DocumentStructuralModel,
    SessionHistoryItem,
    SessionHistoryResponse,
)
from backend.services.universal.analyzer import UniversalDocumentAnalyzer

class UniversalSessionManager:
    """
    Manages isolated document editing sessions, snapshots, and version history.
    Guarantees the original upload remains 100% immutable and provides zero-loss Undo/Redo.
    """

    @staticmethod
    def create_session(file_bytes: bytes, filename: str) -> Tuple[str, DocumentStructuralModel]:
        session_id = f"sess_{uuid.uuid4().hex[:12]}"
        session_dir = SESSIONS_DIR / session_id
        session_dir.mkdir(parents=True, exist_ok=True)

        # 1. Save immutable original
        original_path = session_dir / "original.docx"
        original_path.write_bytes(file_bytes)

        # 2. Create version 0 (working base)
        v0_path = session_dir / "v0.docx"
        shutil.copyfile(str(original_path), str(v0_path))

        # 3. Analyze v0
        analyzer = UniversalDocumentAnalyzer(v0_path)
        model = analyzer.analyze(session_id=session_id, version=0, version_id="v0")

        # 4. Save metadata
        now_iso = datetime.now(timezone.utc).isoformat()
        meta = {
            "session_id": session_id,
            "filename": filename,
            "current_version": 0,
            "max_version": 0,
            "history": [
                {
                    "version": 0,
                    "version_id": "v0",
                    "description": "Initial Upload",
                    "timestamp": now_iso,
                    "affected_counts": {
                        "paragraphs": model.summary.get("total_paragraphs", 0),
                        "tables": model.summary.get("total_tables", 0),
                        "images": model.summary.get("total_images", 0),
                        "links": model.summary.get("total_links", 0),
                    },
                }
            ],
        }
        (session_dir / "meta.json").write_text(json.dumps(meta, indent=2))

        return session_id, model

    @staticmethod
    def get_session_dir(session_id: str) -> Path:
        session_dir = SESSIONS_DIR / session_id
        if not session_dir.exists():
            raise FileNotFoundError(f"Session '{session_id}' not found.")
        return session_dir

    @staticmethod
    def get_meta(session_id: str) -> Dict[str, Any]:
        session_dir = UniversalSessionManager.get_session_dir(session_id)
        meta_file = session_dir / "meta.json"
        if not meta_file.exists():
            raise FileNotFoundError(f"Session metadata not found for '{session_id}'.")
        return json.loads(meta_file.read_text())

    @staticmethod
    def save_meta(session_id: str, meta: Dict[str, Any]):
        session_dir = UniversalSessionManager.get_session_dir(session_id)
        (session_dir / "meta.json").write_text(json.dumps(meta, indent=2))

    @staticmethod
    def get_original_path(session_id: str) -> Path:
        return UniversalSessionManager.get_session_dir(session_id) / "original.docx"

    @staticmethod
    def get_current_path(session_id: str) -> Path:
        meta = UniversalSessionManager.get_meta(session_id)
        curr_ver = meta["current_version"]
        return UniversalSessionManager.get_session_dir(session_id) / f"v{curr_ver}.docx"

    @staticmethod
    def get_model(session_id: str) -> DocumentStructuralModel:
        meta = UniversalSessionManager.get_meta(session_id)
        curr_ver = meta["current_version"]
        max_ver = meta["max_version"]
        curr_path = UniversalSessionManager.get_current_path(session_id)

        analyzer = UniversalDocumentAnalyzer(curr_path)
        model = analyzer.analyze(session_id=session_id, version=curr_ver, version_id=f"v{curr_ver}")
        model.can_undo = (curr_ver > 0)
        model.can_redo = (curr_ver < max_ver)
        return model

    @staticmethod
    def commit_version(session_id: str, new_bytes: bytes, description: str, affected_counts: Dict[str, int]) -> DocumentStructuralModel:
        session_dir = UniversalSessionManager.get_session_dir(session_id)
        meta = UniversalSessionManager.get_meta(session_id)
        
        new_ver = meta["current_version"] + 1
        new_ver_path = session_dir / f"v{new_ver}.docx"
        new_ver_path.write_bytes(new_bytes)

        now_iso = datetime.now(timezone.utc).isoformat()
        
        # Truncate any redone history if user branched after an undo
        history = [h for h in meta.get("history", []) if h["version"] <= meta["current_version"]]
        history.append({
            "version": new_ver,
            "version_id": f"v{new_ver}",
            "description": description,
            "timestamp": now_iso,
            "affected_counts": affected_counts,
        })

        meta["current_version"] = new_ver
        meta["max_version"] = new_ver
        meta["history"] = history
        UniversalSessionManager.save_meta(session_id, meta)

        return UniversalSessionManager.get_model(session_id)

    @staticmethod
    def undo(session_id: str) -> DocumentStructuralModel:
        meta = UniversalSessionManager.get_meta(session_id)
        if meta["current_version"] <= 0:
            raise ValueError("No further operations to undo.")
        meta["current_version"] -= 1
        UniversalSessionManager.save_meta(session_id, meta)
        return UniversalSessionManager.get_model(session_id)

    @staticmethod
    def redo(session_id: str) -> DocumentStructuralModel:
        meta = UniversalSessionManager.get_meta(session_id)
        if meta["current_version"] >= meta["max_version"]:
            raise ValueError("No further operations to redo.")
        meta["current_version"] += 1
        UniversalSessionManager.save_meta(session_id, meta)
        return UniversalSessionManager.get_model(session_id)

    @staticmethod
    def get_history(session_id: str) -> SessionHistoryResponse:
        meta = UniversalSessionManager.get_meta(session_id)
        curr_ver = meta["current_version"]
        max_ver = meta["max_version"]
        return SessionHistoryResponse(
            session_id=session_id,
            current_version=curr_ver,
            current_version_id=f"v{curr_ver}",
            can_undo=(curr_ver > 0),
            can_redo=(curr_ver < max_ver),
            history=[SessionHistoryItem(**item) for item in meta.get("history", [])],
        )
