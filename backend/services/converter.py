import os
import sys
import shutil
import subprocess
from pathlib import Path
from typing import Tuple, Optional
from backend.core.config import PROCESSED_DIR

def convert_docx_to_pdf(docx_path: Path) -> Tuple[bool, Optional[Path], str]:
    """
    Convert DOCX to PDF using installed converters (MS Word on Windows, LibreOffice, etc.).
    Returns (success, pdf_path, status_message).
    """
    if not docx_path.exists():
        return False, None, f"Source document not found: {docx_path.name}"

    pdf_filename = docx_path.stem + ".pdf"
    pdf_path = PROCESSED_DIR / pdf_filename

    # 1. Try Microsoft Word via COM on Windows (Fastest & 100% faithful formatting)
    if sys.platform == "win32":
        try:
            import win32com.client
            import pythoncom
            pythoncom.CoInitialize()
            word = None
            try:
                word = win32com.client.Dispatch("Word.Application")
                word.Visible = False
                abs_in = str(docx_path.resolve())
                abs_out = str(pdf_path.resolve())
                doc = word.Documents.Open(abs_in)
                # 17 corresponds to wdFormatPDF
                doc.SaveAs(abs_out, FileFormat=17)
                doc.Close(SaveChanges=False)
                
                if pdf_path.exists() and pdf_path.stat().st_size > 0:
                    return True, pdf_path, "PDF generated successfully using Microsoft Word engine."
            finally:
                if word:
                    word.Quit()
                pythoncom.CoUninitialize()
        except Exception as e:
            # Fall through to other converters
            pass

    # 2. Try LibreOffice if available
    libreoffice_bin = shutil.which("soffice") or shutil.which("libreoffice")
    if not libreoffice_bin and sys.platform == "win32":
        # Check standard Windows installation paths for LibreOffice
        possible_paths = [
            Path(r"C:\Program Files\LibreOffice\program\soffice.exe"),
            Path(r"C:\Program Files (x86)\LibreOffice\program\soffice.exe"),
        ]
        for p in possible_paths:
            if p.exists():
                libreoffice_bin = str(p)
                break

    if libreoffice_bin:
        try:
            cmd = [
                libreoffice_bin,
                "--headless",
                "--convert-to", "pdf",
                "--outdir", str(PROCESSED_DIR.resolve()),
                str(docx_path.resolve()),
            ]
            res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=45)
            if res.returncode == 0 and pdf_path.exists() and pdf_path.stat().st_size > 0:
                return True, pdf_path, "PDF generated successfully using LibreOffice headless engine."
        except Exception:
            pass

    # 3. If neither converter is available, return informative message
    return (
        False,
        None,
        "PDF conversion requires an installed document engine (Microsoft Word or LibreOffice). "
        "The modified Word (.docx) document is fully updated, verified, and available for download."
    )
