import io
import re
import base64
from typing import List, Dict, Any, Optional, Tuple, Set
from pathlib import Path
from PIL import Image
import docx
from docx.oxml import OxmlElement
from docx.shared import Inches, Pt, RGBColor

from backend.models.universal_schemas import (
    UniversalElement,
    TableStructure,
    ImageElement,
    HyperlinkElement,
    DocumentStructuralModel,
)

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
R_NS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
A_NS = "http://schemas.openxmlformats.org/drawingml/2006/main"
PIC_NS = "http://schemas.openxmlformats.org/drawingml/2006/picture"

def _generate_thumbnail(image_bytes: bytes, max_size=(160, 160)) -> Optional[str]:
    try:
        im = Image.open(io.BytesIO(image_bytes))
        im.thumbnail(max_size)
        buf = io.BytesIO()
        im.save(buf, format="PNG")
        b64 = base64.b64encode(buf.getvalue()).decode("utf-8")
        return f"data:image/png;base64,{b64}"
    except Exception:
        return None

def _get_image_dims(image_bytes: bytes) -> Tuple[int, int, str]:
    try:
        im = Image.open(io.BytesIO(image_bytes))
        return im.width, im.height, im.format or "PNG"
    except Exception:
        return 0, 0, "PNG"

class UniversalDocumentAnalyzer:
    """
    Extracts a high-fidelity structural model from any DOCX document with stable element IDs.
    Does not assume any specific document layout, template, or schema.
    """

    def __init__(self, doc_path: Path):
        self.doc_path = doc_path
        self.doc = docx.Document(str(doc_path))

    def analyze(self, session_id: str, version: int = 0, version_id: str = "v0") -> DocumentStructuralModel:
        elements: List[UniversalElement] = []
        tables: List[TableStructure] = []
        images: List[ImageElement] = []
        links: List[HyperlinkElement] = []

        summary = {
            "total_paragraphs": 0,
            "total_headings": 0,
            "total_tables": 0,
            "total_images": 0,
            "total_links": 0,
            "total_lists": 0,
        }

        # 1. Process Body Paragraphs
        for p_idx, p in enumerate(self.doc.paragraphs):
            text = (p.text or "").strip()
            style_name = getattr(p.style, "name", "")
            lower_style = style_name.lower()
            
            # Check for hyperlinks inside paragraph
            hyperlinks_in_p = p._p.xpath('.//w:hyperlink')
            for h_idx, h in enumerate(hyperlinks_in_p):
                r_id = h.attrib.get(f"{{{R_NS}}}id")
                url = ""
                if r_id and r_id in p.part.rels:
                    url = p.part.rels[r_id].target_ref
                h_text = "".join(h.xpath('.//w:t/text()')).strip()
                if h_text or url:
                    link_elem = HyperlinkElement(
                        link_id=f"link_{len(links)}",
                        link_index=len(links),
                        text=h_text or url,
                        url=url,
                        r_id=r_id,
                        location=f"Paragraph {p_idx + 1}",
                        paragraph_index=p_idx,
                    )
                    links.append(link_elem)
                    summary["total_links"] += 1

            # Check for images inside paragraph
            blips = p._p.xpath('.//a:blip')
            for b_idx, blip in enumerate(blips):
                r_id = blip.attrib.get(f"{{{R_NS}}}embed") or blip.attrib.get(f"{{{R_NS}}}link")
                if r_id and r_id in p.part.rels:
                    image_part = p.part.rels[r_id].target_part
                    img_bytes = image_part.blob
                    w, h, fmt = _get_image_dims(img_bytes)
                    thumb = _generate_thumbnail(img_bytes)
                    img_elem = ImageElement(
                        image_id=f"img_{len(images)}",
                        image_index=len(images),
                        r_id=r_id,
                        paragraph_index=p_idx,
                        location=f"Paragraph {p_idx + 1}",
                        thumbnail=thumb,
                        width_px=w,
                        height_px=h,
                        format=fmt,
                        caption=text if text else None,
                    )
                    images.append(img_elem)
                    summary["total_images"] += 1
                    
                    elements.append(UniversalElement(
                        id=img_elem.image_id,
                        type="image",
                        index=img_elem.image_index,
                        label=f"Image {len(images)} ({w}x{h} {fmt})",
                        content={"width": w, "height": h, "format": fmt, "r_id": r_id},
                        location=f"Paragraph {p_idx + 1}",
                        metadata={"width_px": w, "height_px": h, "r_id": r_id, "paragraph_index": p_idx},
                        capabilities=["replace_image", "remove_image"],
                    ))

            if not text and not blips:
                continue

            # Classify Element Type
            is_heading = (
                "heading" in lower_style or
                "title" in lower_style or
                "subtitle" in lower_style or
                (p.runs and p.runs[0].bold and len(text) < 80 and not text.endswith("."))
            )
            is_list = (
                "list" in lower_style or
                bool(p._p.xpath('./w:pPr/w:numPr')) or
                re.match(r"^(\d+[\.\)]|\*|\-|\u2022)\s+", text)
            )

            elem_type = "heading" if is_heading else ("list_item" if is_list else "paragraph")
            if is_heading:
                summary["total_headings"] += 1
            elif is_list:
                summary["total_lists"] += 1
            else:
                summary["total_paragraphs"] += 1

            # Collect formatting details
            formatting = {
                "style": style_name,
                "is_bold": bool(p.runs and any(r.bold for r in p.runs)),
                "is_italic": bool(p.runs and any(r.italic for r in p.runs)),
                "font_name": p.runs[0].font.name if p.runs and p.runs[0].font else None,
                "font_size_pt": p.runs[0].font.size.pt if p.runs and p.runs[0].font and p.runs[0].font.size else None,
            }

            elements.append(UniversalElement(
                id=f"p_{p_idx}",
                type=elem_type,
                index=p_idx,
                label=f"{elem_type.capitalize()} {p_idx + 1}: {text[:45]}..." if len(text) > 45 else f"{elem_type.capitalize()} {p_idx + 1}: {text}",
                content=text,
                location=f"Paragraph {p_idx + 1}",
                formatting=formatting,
                metadata={"paragraph_index": p_idx, "run_count": len(p.runs), "style": style_name},
                capabilities=["edit_text", "replace_text", "delete_paragraph", "insert_paragraph"],
            ))

        # 2. Process Tables
        for tbl_idx, table in enumerate(self.doc.tables):
            summary["total_tables"] += 1
            row_count = len(table.rows)
            col_count = len(table.columns) if row_count > 0 else 0

            all_rows: List[List[str]] = []
            has_merged = False

            for r_idx, row in enumerate(table.rows):
                row_vals: List[str] = []
                for c_idx, cell in enumerate(row.cells):
                    cell_text = (cell.text or "").strip()
                    row_vals.append(cell_text)
                    
                    # Check for cell hyperlinks
                    for h in cell._tc.xpath('.//w:hyperlink'):
                        r_id = h.attrib.get(f"{{{R_NS}}}id")
                        url = ""
                        if r_id and r_id in cell.part.rels:
                            url = cell.part.rels[r_id].target_ref
                        h_text = "".join(h.xpath('.//w:t/text()')).strip()
                        if h_text or url:
                            links.append(HyperlinkElement(
                                link_id=f"link_{len(links)}",
                                link_index=len(links),
                                text=h_text or url,
                                url=url,
                                r_id=r_id,
                                location=f"Table {tbl_idx + 1}, Row {r_idx + 1}, Col {c_idx + 1}",
                            ))
                            summary["total_links"] += 1

                    # Check for merged cell indicators
                    if cell._tc.xpath('.//w:gridSpan') or cell._tc.xpath('.//w:vMerge'):
                        has_merged = True

                all_rows.append(row_vals)

            headers = all_rows[0] if all_rows else []
            data_rows = all_rows[1:] if len(all_rows) > 1 else []

            tbl_struct = TableStructure(
                table_id=f"tbl_{tbl_idx}",
                table_index=tbl_idx,
                location=f"Table {tbl_idx + 1}",
                headers=headers,
                rows=data_rows,
                all_rows=all_rows,
                row_count=row_count,
                col_count=col_count,
                has_merged_cells=has_merged,
            )
            tables.append(tbl_struct)

            elements.append(UniversalElement(
                id=tbl_struct.table_id,
                type="table",
                index=tbl_idx,
                label=f"Table {tbl_idx + 1} ({row_count} rows, {col_count} cols)",
                content={"headers": headers, "data_rows_count": len(data_rows), "total_rows": row_count},
                location=f"Table {tbl_idx + 1}",
                metadata={
                    "table_index": tbl_idx,
                    "row_count": row_count,
                    "col_count": col_count,
                    "headers": headers,
                    "has_merged_cells": has_merged,
                },
                capabilities=[
                    "filter_rows",
                    "delete_rows",
                    "keep_rows",
                    "replace_column",
                    "replace_all",
                    "edit_cell",
                    "add_row",
                    "delete_row",
                    "duplicate_row",
                    "sort",
                    "add_column",
                    "remove_column",
                    "rename_column",
                    "detect_duplicates",
                ],
            ))

        return DocumentStructuralModel(
            session_id=session_id,
            filename=self.doc_path.name,
            file_size=self.doc_path.stat().st_size if self.doc_path.exists() else 0,
            version=version,
            version_id=version_id,
            total_elements=len(elements),
            summary=summary,
            elements=elements,
            tables=tables,
            images=images,
            links=links,
            can_undo=(version > 0),
            can_redo=False,
        )
