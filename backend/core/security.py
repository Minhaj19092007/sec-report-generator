import os
import re
import uuid
import time
import zipfile
from pathlib import Path
from typing import Tuple, Optional
from pypdf import PdfReader
from backend.core.config import (
    ALLOWED_EXTENSIONS,
    MAX_UPLOAD_SIZE,
    DOCX_MAGIC_BYTES,
    PDF_MAGIC_BYTES,
    UPLOAD_DIR,
    PROCESSED_DIR,
)

def sanitize_filename(filename: str) -> str:
    """Sanitize filename to prevent directory traversal and remove unsafe chars."""
    basename = os.path.basename(filename)
    clean_name = re.sub(r'[^a-zA-Z0-9_.-]', '_', basename)
    return clean_name or "document.docx"

def validate_file_signature(content: bytes, extension: str) -> Tuple[bool, str]:
    """Validate file content matches its extension using magic bytes."""
    ext = extension.lower()
    if ext == ".docx":
        # Check ZIP magic bytes
        has_zip_magic = any(content.startswith(magic) for magic in DOCX_MAGIC_BYTES)
        if not has_zip_magic:
            return False, "Invalid DOCX format: file signature does not match a valid Word (DOCX) package."
        # Verify it's a valid zip package with word/document.xml
        try:
            import io
            with zipfile.ZipFile(io.BytesIO(content)) as zf:
                bad_file = zf.testzip()
                if bad_file:
                    return False, f"Corrupted DOCX archive detected at: {bad_file}"
                # Must contain word/document.xml or [Content_Types].xml
                namelist = zf.namelist()
                if not any(f.endswith("document.xml") for f in namelist):
                    return False, "Uploaded file is a zip archive, but not a valid Word (.docx) document."
        except zipfile.BadZipFile:
            return False, "Corrupted or damaged DOCX file."
        except Exception as e:
            return False, f"Failed to verify DOCX integrity: {str(e)}"
    elif ext == ".pdf":
        has_pdf_magic = any(content.startswith(magic) for magic in PDF_MAGIC_BYTES)
        if not has_pdf_magic:
            return False, "Invalid PDF format: file signature does not match PDF specification (%PDF-)."
        try:
            import io
            reader = PdfReader(io.BytesIO(content))
            if reader.is_encrypted:
                return False, "Password-protected PDF files cannot be processed. Please provide an unencrypted PDF."
            if len(reader.pages) == 0:
                return False, "The uploaded PDF document contains no pages."
        except Exception as e:
            return False, f"Failed to parse PDF document: {str(e)}"
    else:
        return False, f"Unsupported file extension: {ext}. Only .docx and .pdf are supported."

    return True, ""

def generate_secure_file_path(original_filename: str, folder: Path = UPLOAD_DIR) -> Tuple[str, Path]:
    """Generate a unique document ID and secure local file path."""
    clean_name = sanitize_filename(original_filename)
    doc_id = str(uuid.uuid4())
    secure_filename = f"{doc_id}_{clean_name}"
    return doc_id, folder / secure_filename

def cleanup_old_files(max_age_seconds: int = 3600 * 4):
    """Remove files older than max_age_seconds to maintain hygiene."""
    now = time.time()
    for directory in [UPLOAD_DIR, PROCESSED_DIR]:
        if not directory.exists():
            continue
        for file_path in directory.iterdir():
            if file_path.is_file():
                try:
                    if now - file_path.stat().st_mtime > max_age_seconds:
                        file_path.unlink(missing_ok=True)
                except Exception:
                    pass
