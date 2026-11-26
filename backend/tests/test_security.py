import pytest
from pathlib import Path
from backend.core.security import validate_file_signature, sanitize_filename

def test_sanitize_filename():
    assert sanitize_filename("safe_report.docx") == "safe_report.docx"
    assert sanitize_filename("../../../etc/passwd.docx") == "passwd.docx"
    assert sanitize_filename("report with spaces and (special).docx") == "report_with_spaces_and__special_.docx"

def test_validate_docx_signature_valid(tmp_path):
    # A real valid DOCX bytes header (PK\x03\x04 with a zip structure)
    sample_path = Path("sample/Idea to Complete Electronics Product Development Lifecycle report.docx")
    if sample_path.exists():
        content = sample_path.read_bytes()
        valid, msg = validate_file_signature(content, ".docx")
        assert valid is True
        assert msg == ""

def test_validate_docx_signature_corrupted():
    fake_docx = b"PK\x03\x04not-a-real-zip-archive-corrupted-data"
    valid, msg = validate_file_signature(fake_docx, ".docx")
    assert valid is False
    assert "Corrupted" in msg or "Failed" in msg or "not a valid Word" in msg

def test_validate_docx_signature_invalid_magic():
    fake_docx = b"THIS IS NOT A ZIP"
    valid, msg = validate_file_signature(fake_docx, ".docx")
    assert valid is False
    assert "Invalid DOCX format" in msg

def test_validate_pdf_signature_valid():
    valid_pdf = b"%PDF-1.4\n1 0 obj\n<<\n/Type /Catalog\n/Pages 2 0 R\n>>\nendobj\n2 0 obj\n<<\n/Type /Pages\n/Count 1\n/Kids [3 0 R]\n>>\nendobj\n3 0 obj\n<<\n/Type /Page\n/Parent 2 0 R\n/MediaBox [0 0 612 792]\n>>\nendobj\nxref\n0 4\n0000000000 65535 f \n0000000009 00000 n \n0000000058 00000 n \n0000000115 00000 n \ntrailer\n<<\n/Size 4\n/Root 1 0 R\n>>\nstartxref\n190\n%%EOF"
    valid, msg = validate_file_signature(valid_pdf, ".pdf")
    assert valid is True

def test_validate_pdf_signature_invalid_magic():
    invalid_pdf = b"NOT A PDF HEADER"
    valid, msg = validate_file_signature(invalid_pdf, ".pdf")
    assert valid is False
    assert "Invalid PDF format" in msg
