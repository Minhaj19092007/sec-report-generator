import json
import uuid
import re
import datetime
from pathlib import Path
from typing import Tuple, Dict, Any, List

from backend.core.config import PDF_SESSIONS_DIR
from backend.models.pdf_schemas import (
    PdfStructuralModel,
    PdfSessionHistoryResponse,
    PdfSessionHistoryItem,
)
from backend.services.pdf.analyzer import PdfAnalyzer

class PdfSessionManager:
    """
    Dedicated Session Manager for Universal PDF Automation.
    Strictly isolated: manages sessions solely within PDF_SESSIONS_DIR.
    Rejects DOCX files, prevents path traversal, and enforces independent version timelines.
    """

    @classmethod
    def _validate_session_id(cls, session_id: str) -> Path:
        """Validates session_id and ensures path does not traverse outside PDF_SESSIONS_DIR."""
        if not session_id or not re.match(r"^pdf_sess_[a-zA-Z0-9_-]+$", session_id):
            raise ValueError(f"Invalid PDF session ID: '{session_id}'. Must start with 'pdf_sess_'.")
        
        session_dir = (PDF_SESSIONS_DIR / session_id).resolve()
        pdf_root = PDF_SESSIONS_DIR.resolve()

        try:
            session_dir.relative_to(pdf_root)
        except ValueError:
            raise PermissionError("Path traversal violation: Access outside PDF session storage is strictly prohibited.")

        if not session_dir.exists():
            raise FileNotFoundError(f"PDF session '{session_id}' not found.")

        return session_dir

    @classmethod
    def create_session(cls, content: bytes, filename: str) -> Tuple[str, PdfStructuralModel]:
        """Creates a new isolated PDF session with an immutable original copy and v0 snapshot."""
        # Enforce PDF file signature
        if not content.startswith(b"%PDF-"):
            raise ValueError("Invalid file format. Universal PDF Automation accepts only valid PDF documents.")

        # Rejection of DOCX extensions
        if Path(filename).suffix.lower() == ".docx":
            raise ValueError("DOCX files are prohibited in Universal PDF Automation. Please use the DOCX workspace.")

        session_id = f"pdf_sess_{uuid.uuid4().hex[:12]}"
        session_dir = PDF_SESSIONS_DIR / session_id
        session_dir.mkdir(parents=True, exist_ok=True)

        original_path = session_dir / "original.pdf"
        original_path.write_bytes(content)

        v0_path = session_dir / "v0.pdf"
        v0_path.write_bytes(content)

        now_iso = datetime.datetime.now(datetime.timezone.utc).isoformat()
        metadata: Dict[str, Any] = {
            "session_id": session_id,
            "filename": filename,
            "current_version": 0,
            "max_version": 0,
            "created_at": now_iso,
            "history": [
                {
                    "version": 0,
                    "version_id": "v0",
                    "description": "Initial PDF Upload",
                    "timestamp": now_iso,
                    "affected_counts": {},
                }
            ],
        }

        meta_file = session_dir / "metadata.json"
        meta_file.write_text(json.dumps(metadata, indent=2), encoding="utf-8")

        model = PdfAnalyzer.analyze_bytes(content, session_id, filename, version=0)
        return session_id, model

    @classmethod
    def get_meta(cls, session_id: str) -> Dict[str, Any]:
        session_dir = cls._validate_session_id(session_id)
        meta_file = session_dir / "metadata.json"
        if not meta_file.exists():
            raise FileNotFoundError(f"Session metadata for '{session_id}' is missing.")
        return json.loads(meta_file.read_text(encoding="utf-8"))

    @classmethod
    def get_current_path(cls, session_id: str) -> Path:
        session_dir = cls._validate_session_id(session_id)
        meta = cls.get_meta(session_id)
        curr_ver = meta.get("current_version", 0)
        return session_dir / f"v{curr_ver}.pdf"

    @classmethod
    def get_original_path(cls, session_id: str) -> Path:
        session_dir = cls._validate_session_id(session_id)
        return session_dir / "original.pdf"

    @classmethod
    def get_model(cls, session_id: str) -> PdfStructuralModel:
        curr_path = cls.get_current_path(session_id)
        meta = cls.get_meta(session_id)
        curr_ver = meta.get("current_version", 0)
        max_ver = meta.get("max_version", 0)
        filename = meta.get("filename", "document.pdf")

        model = PdfAnalyzer.analyze_file(curr_path, session_id, filename, version=curr_ver)
        model.can_undo = curr_ver > 0
        model.can_redo = curr_ver < max_ver
        return model

    @classmethod
    def commit_version(
        cls,
        session_id: str,
        new_bytes: bytes,
        description: str,
        affected_counts: Dict[str, int],
    ) -> PdfStructuralModel:
        session_dir = cls._validate_session_id(session_id)
        meta = cls.get_meta(session_id)
        curr_ver = meta.get("current_version", 0)
        next_ver = curr_ver + 1

        # Write version snapshot
        ver_path = session_dir / f"v{next_ver}.pdf"
        ver_path.write_bytes(new_bytes)

        now_iso = datetime.datetime.now(datetime.timezone.utc).isoformat()
        item = {
            "version": next_ver,
            "version_id": f"v{next_ver}",
            "description": description,
            "timestamp": now_iso,
            "affected_counts": affected_counts,
        }

        # Truncate forward history on new branch commit
        hist = meta.get("history", [])[: curr_ver + 1]
        hist.append(item)

        meta["current_version"] = next_ver
        meta["max_version"] = next_ver
        meta["history"] = hist

        meta_file = session_dir / "metadata.json"
        meta_file.write_text(json.dumps(meta, indent=2), encoding="utf-8")

        return cls.get_model(session_id)

    @classmethod
    def undo(cls, session_id: str) -> PdfStructuralModel:
        session_dir = cls._validate_session_id(session_id)
        meta = cls.get_meta(session_id)
        curr_ver = meta.get("current_version", 0)

        if curr_ver <= 0:
            raise ValueError("Already at the initial PDF version. Cannot undo further.")

        meta["current_version"] = curr_ver - 1
        meta_file = session_dir / "metadata.json"
        meta_file.write_text(json.dumps(meta, indent=2), encoding="utf-8")

        return cls.get_model(session_id)

    @classmethod
    def redo(cls, session_id: str) -> PdfStructuralModel:
        session_dir = cls._validate_session_id(session_id)
        meta = cls.get_meta(session_id)
        curr_ver = meta.get("current_version", 0)
        max_ver = meta.get("max_version", 0)

        if curr_ver >= max_ver:
            raise ValueError("Already at the latest PDF version. Cannot redo.")

        meta["current_version"] = curr_ver + 1
        meta_file = session_dir / "metadata.json"
        meta_file.write_text(json.dumps(meta, indent=2), encoding="utf-8")

        return cls.get_model(session_id)

    @classmethod
    def get_history(cls, session_id: str) -> PdfSessionHistoryResponse:
        meta = cls.get_meta(session_id)
        curr_ver = meta.get("current_version", 0)
        max_ver = meta.get("max_version", 0)

        items = [
            PdfSessionHistoryItem(
                version=h.get("version", 0),
                version_id=h.get("version_id", "v0"),
                description=h.get("description", ""),
                timestamp=h.get("timestamp", ""),
                affected_counts=h.get("affected_counts", {}),
            )
            for h in meta.get("history", [])
        ]

        return PdfSessionHistoryResponse(
            session_id=session_id,
            current_version=curr_ver,
            max_version=max_ver,
            history=items,
            can_undo=curr_ver > 0,
            can_redo=curr_ver < max_ver,
        )
