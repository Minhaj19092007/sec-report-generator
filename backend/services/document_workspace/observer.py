from __future__ import annotations

import io
import re
import shutil
import subprocess
import tempfile
import uuid
from pathlib import Path
from typing import Any

from docx import Document
from pypdf import PdfReader

try:
    import fitz  # PyMuPDF: optional, used for PDF image bounds and page rendering
except Exception:
    fitz = None

try:
    from PIL import Image
except Exception:
    Image = None

try:
    import pytesseract
except Exception:
    pytesseract = None


def _normalise_text(value: str) -> str:
    return re.sub(r"\s+", " ", value or "").strip()


def _docx_image_relationships(doc: Document, session_dir: Path) -> list[dict[str, Any]]:
    images = []
    seen = set()
    for rel_id, rel in doc.part.rels.items():
        if "image" not in rel.reltype:
            continue
        part = rel.target_part
        blob = part.blob
        digest = __import__("hashlib").sha256(blob).hexdigest()
        if digest in seen:
            continue
        seen.add(digest)
        suffix = Path(str(part.partname)).suffix or ".bin"
        name = f"image_{len(images)+1}{suffix}"
        (session_dir / "media").mkdir(exist_ok=True)
        (session_dir / "media" / name).write_bytes(blob)
        width = height = None
        if Image:
            try:
                with Image.open(io.BytesIO(blob)) as im:
                    width, height = im.size
            except Exception:
                pass
        images.append({
            "id": f"img_{len(images)+1}", "kind": "image",
            "filename": name, "path": f"media/{name}",
            "relationship_id": rel_id, "width_px": width, "height_px": height,
            "source": "docx_embedded", "page": None, "bbox": None,
            "caption_candidate": None,
        })
    return images


def _analyse_docx(path: Path, session_dir: Path) -> dict[str, Any]:
    doc = Document(str(path))
    elements: list[dict[str, Any]] = []
    images = _docx_image_relationships(doc, session_dir)
    para_idx = 0
    table_idx = 0
    # Body order is retained for paragraphs/tables. Image relationships are separately catalogued.
    for child in doc.element.body.iterchildren():
        tag = child.tag.rsplit("}", 1)[-1]
        if tag == "p":
            from docx.text.paragraph import Paragraph
            para = Paragraph(child, doc)
            txt = _normalise_text(para.text)
            if txt:
                style = para.style.name if para.style else "Normal"
                kind = "heading" if style.lower().startswith("heading") or style.lower() == "title" else "paragraph"
                elements.append({
                    "id": f"p_{para_idx+1}", "kind": kind, "index": len(elements),
                    "text": txt, "style": style, "location": f"Body paragraph {para_idx+1}",
                    "section": None, "source": "docx_xml",
                })
            para_idx += 1
        elif tag == "tbl":
            from docx.table import Table
            table = Table(child, doc)
            rows = [[_normalise_text(c.text) for c in row.cells] for row in table.rows]
            elements.append({
                "id": f"table_{table_idx+1}", "kind": "table", "index": len(elements),
                "rows": rows, "row_count": len(rows),
                "column_count": max((len(r) for r in rows), default=0),
                "location": f"Body table {table_idx+1}", "source": "docx_xml",
            })
            table_idx += 1
    return {
        "format": "docx", "page_count": None, "elements": elements, "images": images,
        "text_coverage": "extractable OOXML text; headers/footers and text boxes are not yet included",
        "warnings": ["DOCX floating objects, text boxes, SmartArt and header/footer content are not fully indexed in this first implementation."],
    }


def _analyse_pdf(path: Path, session_dir: Path) -> dict[str, Any]:
    reader = PdfReader(str(path))
    elements: list[dict[str, Any]] = []
    images: list[dict[str, Any]] = []
    warnings: list[str] = []
    use_ocr = False
    pages = []
    fitz_doc = fitz.open(str(path)) if fitz else None

    for page_no, page in enumerate(reader.pages, start=1):
        text = page.extract_text() or ""
        clean = [line.strip() for line in text.splitlines() if line.strip()]
        for line_no, line in enumerate(clean, start=1):
            elements.append({
                "id": f"page_{page_no}_line_{line_no}", "kind": "paragraph",
                "index": len(elements), "text": line,
                "location": f"Page {page_no}, extracted line {line_no}",
                "page": page_no, "source": "pdf_text_layer",
            })
        page_images = []
        if fitz_doc:
            fpage = fitz_doc[page_no - 1]
            for img_info in fpage.get_images(full=True):
                xref = img_info[0]
                try:
                    extracted = fitz_doc.extract_image(xref)
                    blob = extracted["image"]
                    ext = extracted.get("ext", "bin")
                    name = f"page_{page_no}_image_{len(images)+1}.{ext}"
                    (session_dir / "media").mkdir(exist_ok=True)
                    (session_dir / "media" / name).write_bytes(blob)
                    rects = fpage.get_image_rects(xref)
                    bbox = list(rects[0]) if rects else None
                    w = extracted.get("width")
                    h = extracted.get("height")
                    item = {
                        "id": f"img_{len(images)+1}", "kind": "image",
                        "filename": name, "path": f"media/{name}",
                        "width_px": w, "height_px": h, "page": page_no,
                        "bbox": bbox, "source": "pdf_embedded",
                        "occurrence_count": len(rects), "caption_candidate": None,
                    }
                    images.append(item)
                    page_images.append(item["id"])
                except Exception as exc:
                    warnings.append(f"Could not extract one image on page {page_no}: {type(exc).__name__}")
        if not text.strip() and pytesseract and fitz_doc and Image:
            try:
                pix = fitz_doc[page_no - 1].get_pixmap(matrix=fitz.Matrix(2, 2), alpha=False)
                img = Image.open(io.BytesIO(pix.tobytes("png")))
                ocr_text = pytesseract.image_to_string(img).strip()
                if ocr_text:
                    use_ocr = True
                    for line_no, line in enumerate([x.strip() for x in ocr_text.splitlines() if x.strip()], 1):
                        elements.append({
                            "id": f"page_{page_no}_ocr_{line_no}", "kind": "paragraph",
                            "index": len(elements), "text": line,
                            "location": f"Page {page_no}, OCR line {line_no}",
                            "page": page_no, "source": "tesseract_ocr",
                        })
            except Exception as exc:
                warnings.append(f"OCR unavailable on page {page_no}: {type(exc).__name__}")
        pages.append({
            "page": page_no, "width": float(page.mediabox.width),
            "height": float(page.mediabox.height), "rotation": int(page.get("/Rotate", 0) or 0),
            "image_ids": page_images, "has_text_layer": bool(text.strip()),
        })
    if not fitz:
        warnings.append("Install PyMuPDF to enable PDF image extraction, image occurrence bounds and OCR page rendering.")
    if pytesseract and not use_ocr:
        warnings.append("No OCR was needed or no scanned-page text was detected; OCR execution also requires the Tesseract executable.")
    if not pytesseract:
        warnings.append("pytesseract is not installed; scanned-page OCR is disabled.")
    if fitz_doc:
        fitz_doc.close()
    return {
        "format": "pdf", "page_count": len(reader.pages), "pages": pages,
        "elements": elements, "images": images,
        "text_coverage": "PDF text layer plus OCR only on pages with no extractable text (when dependencies are available)",
        "warnings": warnings,
    }


def analyse_document(source: Path, session_dir: Path, original_filename: str) -> dict[str, Any]:
    ext = source.suffix.lower()
    if ext == ".doc":
        converted = convert_legacy_doc(source, session_dir)
        source = converted
        ext = ".docx"
    if ext == ".docx":
        result = _analyse_docx(source, session_dir)
    elif ext == ".pdf":
        result = _analyse_pdf(source, session_dir)
    else:
        raise ValueError("Supported formats are PDF, DOCX and legacy DOC.")
    result.update({
        "filename": original_filename,
        "element_count": len(result["elements"]),
        "image_count": len(result["images"]),
    })
    return result


def convert_legacy_doc(source: Path, session_dir: Path) -> Path:
    if __import__("os").name != "nt":
        raise ValueError("Legacy .doc conversion requires Windows with Microsoft Word installed.")
    try:
        import win32com.client
        word = win32com.client.DispatchEx("Word.Application")
        word.Visible = False
        output = session_dir / "converted.docx"
        try:
            doc = word.Documents.Open(str(source.resolve()), ReadOnly=True)
            doc.SaveAs(str(output.resolve()), FileFormat=16)
            doc.Close(False)
        finally:
            word.Quit()
        if not output.exists():
            raise RuntimeError("Word conversion did not produce a DOCX file.")
        return output
    except Exception as exc:
        raise ValueError(f"Could not convert .doc. Microsoft Word/COM is required: {exc}") from exc
