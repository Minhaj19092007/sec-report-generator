import os
import tempfile
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent.parent

if os.environ.get("VERCEL"):
    _tmp = Path(tempfile.gettempdir())
    UPLOAD_DIR = _tmp / "uploads"
    PROCESSED_DIR = _tmp / "processed"
    SESSIONS_DIR = _tmp / "sessions"
    PDF_SESSIONS_DIR = _tmp / "pdf_sessions"
else:
    UPLOAD_DIR = BASE_DIR / "uploads"
    PROCESSED_DIR = BASE_DIR / "processed"
    SESSIONS_DIR = BASE_DIR / "sessions"
    PDF_SESSIONS_DIR = BASE_DIR / "pdf_sessions"

SAMPLE_DIR = BASE_DIR / "sample"
SDG_ASSETS_DIR = BASE_DIR / "backend" / "assets" / "sdg_logos"

UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
SDG_ASSETS_DIR.mkdir(parents=True, exist_ok=True)
SESSIONS_DIR.mkdir(parents=True, exist_ok=True)
PDF_SESSIONS_DIR.mkdir(parents=True, exist_ok=True)

MAX_UPLOAD_SIZE = 50 * 1024 * 1024  # 50 MB
ALLOWED_EXTENSIONS = {".docx", ".pdf"}

# Gallery Upload Safeguards
MAX_GALLERY_PHOTO_FILE_SIZE = 15 * 1024 * 1024  # 15 MB per photo
MAX_TOTAL_GALLERY_SIZE = 100 * 1024 * 1024  # 100 MB total per upload operation
MAX_IMAGE_DIMENSION = 10000  # Max pixel dimension (width or height)
ALLOWED_IMAGE_FORMATS = {"PNG", "JPEG", "JPG", "MPO", "WEBP", "BMP", "TIFF", "JFIF"}

# AI Service Configuration
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "")

DOCX_MAGIC_BYTES = [
    b"PK\x03\x04",
    b"PK\x05\x06",
    b"PK\x07\x08",
]
PDF_MAGIC_BYTES = [b"%PDF-"]
