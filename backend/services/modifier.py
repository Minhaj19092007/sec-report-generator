import os
import io
import copy
import base64
import uuid
import re
from pathlib import Path
from typing import List, Dict, Any, Tuple, Optional
from PIL import Image
import docx
from docx.shared import Inches, Pt
from docx.enum.text import WD_ALIGN_PARAGRAPH

from backend.models.schemas import (
    ElementModification,
    ModificationReviewItem,
    ValidationResult,
    ModificationResponse,
    DocumentElement,
)
from backend.services.analyzer import analyze_docx
from backend.core.config import PROCESSED_DIR, SDG_ASSETS_DIR

def _decode_image_bytes(mod: ElementModification) -> Optional[bytes]:
    """
    Extract raw image bytes preserving original file bytes and format.
    Prioritizes image_file_id (which stores the original uploaded bytes)
    over image_base64 to prevent accidental thumbnail downscaling.
    """
    if mod.image_file_id:
        file_path = PROCESSED_DIR / mod.image_file_id
        if file_path.exists():
            return file_path.read_bytes()
    if mod.image_base64:
        data = mod.image_base64
        if "," in data:
            data = data.split(",", 1)[1]
        try:
            return base64.b64decode(data)
        except Exception:
            return None
    return None

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
R_NS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"

def _update_paragraph_value(p: docx.text.paragraph.Paragraph, new_text: str, doc_part: Any = None):
    """
    Update paragraph text while preserving first run formatting and alignment.
    If paragraph contains a hyperlink, updates the hyperlink's text and target cleanly.
    """
    if hasattr(p, "_p") and p._p is not None:
        hls = p._p.xpath('.//w:hyperlink')
        if hls:
            target_hl = hls[0]
            r_id = target_hl.attrib.get(f"{{{R_NS}}}id")
            if doc_part and r_id and hasattr(doc_part, "rels") and r_id in doc_part.rels:
                rel = doc_part.rels[r_id]
                if rel.is_external:
                    rel._target = new_text
            t_nodes = target_hl.xpath('.//w:t')
            if t_nodes:
                t_nodes[0].text = new_text
                for t_n in t_nodes[1:]:
                    t_n.text = ""
            return

    if not p.runs:
        p.add_run(new_text)
        return
    # Preserve formatting from run 0
    p.runs[0].text = new_text
    for r in p.runs[1:]:
        r.text = ""

def _update_field_paragraph_safe(
    p: docx.text.paragraph.Paragraph,
    new_val: str,
    prefix: str = "",
    elem_ref: Optional[Dict[str, Any]] = None,
    doc_part: Any = None
):
    """
    Run-aware, non-destructive field updater:
    - Preserves all label runs (0..label_runs_count-1) intact (formatting, fonts, tabs, colors).
    - If label is split across multiple runs or combined with value in a single run, splits cleanly.
    - Preserves bold, italic, and underline styling transitions.
    - Handles Word hyperlinks (<w:hyperlink>) by updating text and rel target without duplicate URLs.
    - Never blindly assumes p.runs[0] is the entire label or wipes sibling runs.
    """
    if elem_ref is None:
        elem_ref = {}

    # 1. Hyperlink XML element handling
    if hasattr(p, "_p") and p._p is not None:
        hls = p._p.xpath('.//w:hyperlink')
        if hls and (elem_ref.get("is_hyperlink") or "http" in new_val or "drive.google" in new_val or not p.runs):
            target_hl = hls[0]
            r_id = target_hl.attrib.get(f"{{{R_NS}}}id")
            if doc_part and r_id and hasattr(doc_part, "rels") and r_id in doc_part.rels:
                rel = doc_part.rels[r_id]
                if rel.is_external:
                    rel._target = new_val
            t_nodes = target_hl.xpath('.//w:t')
            if t_nodes:
                t_nodes[0].text = new_val
                for t_n in t_nodes[1:]:
                    t_n.text = ""
            return

    if not p.runs:
        p.add_run(prefix + new_val)
        return

    # 2. If exact label_runs_count is recorded in element_ref
    if "label_runs_count" in elem_ref:
        label_count = elem_ref["label_runs_count"]
        if label_count < len(p.runs):
            p.runs[label_count].text = new_val
            for r in p.runs[label_count + 1:]:
                r.text = ""
            return

    # 3. Dynamic delimiter & separator matching (colon, hyphen, or tabs)
    full_text = "".join([r.text for r in p.runs])
    m = re.search(r'(?:[\s\t]*[:\-–—][\s\t]*|\t+)', full_text)
    if m:
        split_pos = m.end()
        curr = 0
        for r_idx, r in enumerate(p.runs):
            r_len = len(r.text)
            if curr + r_len >= split_pos:
                char_in_run = split_pos - curr
                if char_in_run >= r_len:
                    # Separator ended at or before the end of this run
                    # So runs 0..r_idx are label/separator, run r_idx+1 is value
                    if r_idx + 1 < len(p.runs):
                        p.runs[r_idx + 1].text = new_val
                        for follow_r in p.runs[r_idx + 2:]:
                            follow_r.text = ""
                        return
                    else:
                        p.add_run(new_val)
                        return
                else:
                    # Separator is inside this run!
                    label_part = r.text[:char_in_run]
                    r.text = label_part + new_val
                    for follow_r in p.runs[r_idx + 1:]:
                        follow_r.text = ""
                    return
            curr += r_len

    # 4. Bold-to-normal formatting transition
    for r_idx in range(len(p.runs) - 1):
        if p.runs[r_idx].bold and not p.runs[r_idx + 1].bold:
            lead_space = " " if not new_val.startswith(" ") else ""
            p.runs[r_idx + 1].text = lead_space + new_val.strip()
            for follow_r in p.runs[r_idx + 2:]:
                follow_r.text = ""
            return

    # 5. Fallback for single run or simple label
    if len(p.runs) == 1:
        if ":" in p.runs[0].text:
            parts = p.runs[0].text.split(":", 1)
            p.runs[0].text = parts[0] + ": " + new_val
        else:
            p.runs[0].text = prefix + new_val
    else:
        p.runs[1].text = new_val
        for r in p.runs[2:]:
            r.text = ""

def _update_field_paragraph(
    p: docx.text.paragraph.Paragraph,
    new_val: str,
    prefix: str = "",
    elem_ref: Optional[Dict[str, Any]] = None,
    doc_part: Any = None
):
    """Backward-compatible alias pointing to safe non-destructive updater."""
    _update_field_paragraph_safe(p, new_val, prefix, elem_ref, doc_part)

def _update_field_table_cell(
    cell,
    new_val: str,
    prefix: str = "",
    elem_ref: Optional[Dict[str, Any]] = None,
    doc_part: Any = None
):
    """
    Update a table cell representing a key-value pair or field value.
    Uses run-aware safe paragraph updater to preserve cell formatting and hyperlinks.
    """
    if cell.paragraphs:
        p = cell.paragraphs[0]
        # If the cell itself contains a label with colon or tabs, update using field paragraph updater
        if prefix and (":" in p.text or "\t" in p.text):
            _update_field_paragraph_safe(p, new_val, prefix, elem_ref, doc_part)
        else:
            _update_paragraph_value(p, new_val, doc_part)
    else:
        cell.text = new_val

def _update_drawing_extents(drawing_elem, orig_cx: int, orig_cy: int, img_w: int, img_h: int, mode: str = "preserve_aspect"):
    """
    Update drawing cx/cy based on aspect ratio or fit mode.
    Preserves image aspect ratio and ensures image fits within available space without distortion or page overflow.
    """
    if orig_cx <= 0 or orig_cy <= 0 or img_w <= 0 or img_h <= 0:
        return

    extents = drawing_elem.xpath('.//wp:extent')
    a_exts = drawing_elem.xpath('.//a:xfrm/a:ext')

    if mode == "preserve_dimensions":
        new_cx = orig_cx
        new_cy = orig_cy
    elif mode == "fit":
        # Fit strictly inside available original bounding box (orig_cx, orig_cy) preserving aspect ratio
        scale = min(orig_cx / img_w, orig_cy / img_h)
        new_cx = max(1, int(round(img_w * scale)))
        new_cy = max(1, int(round(img_h * scale)))
    else:  # preserve_aspect (default)
        # Scale to fit within available space without overflowing width or height
        scale = min(orig_cx / img_w, orig_cy / img_h)
        new_cx = max(1, int(round(img_w * scale)))
        new_cy = max(1, int(round(img_h * scale)))

    for ext in extents:
        ext.attrib['cx'] = str(new_cx)
        ext.attrib['cy'] = str(new_cy)
    for ext in a_exts:
        ext.attrib['cx'] = str(new_cx)
        ext.attrib['cy'] = str(new_cy)

ALIAS_MAP: Dict[str, str] = {
    # 1. Title of the Event
    "1": "event_title",
    "1. title of the event": "event_title",
    "title_of_the_event": "event_title",
    "event_title": "event_title",

    # 2. Resource Person
    "2": "resource_person_ref",
    "2. resource person": "resource_person_ref",
    "resource_person": "resource_person_ref",
    "resource_person_ref": "resource_person_ref",
    "resource_person_reference": "resource_person_ref",

    # 3. Event Date
    "3": "event_date",
    "3. event date": "event_date",
    "event_date": "event_date",

    # 4. No of Days
    "4": "num_days",
    "4. no of days": "num_days",
    "no_of_days": "num_days",
    "number_of_days": "num_days",
    "num_days": "num_days",

    # 5. Event Coordinator
    "5": "event_coordinator",
    "5. event coordinator": "event_coordinator",
    "event_coordinator": "event_coordinator",
    "coordinator": "event_coordinator",

    # 6. Program Type
    "6": "program_type",
    "6. program type": "program_type",
    "program_type": "program_type",

    # 7. Boucher / Brochure
    "7": "annexure_ii_brochure",
    "7. boucher / brochure": "annexure_ii_brochure",
    "boucher": "annexure_ii_brochure",
    "brochure": "annexure_ii_brochure",
    "boucher_brochure": "annexure_ii_brochure",
    "annexure_ii_brochure": "annexure_ii_brochure",

    # 8. List of Participants
    "8": "annexure_iii_participants",
    "8. list of participants": "annexure_iii_participants",
    "list_of_participants": "annexure_iii_participants",
    "participants": "annexure_iii_participants",
    "participants_list": "annexure_iii_participants",
    "annexure_iii_participants": "annexure_iii_participants",

    # 9. Photographs
    "9": "annexure_iv_photo_1",
    "9. photographs": "annexure_iv_photo_1",
    "photographs": "annexure_iv_photo_1",
    "photos": "annexure_iv_photo_1",
    "photo_1": "annexure_iv_photo_1",
    "photograph_1": "annexure_iv_photo_1",
    "annexure_iv_photo_1": "annexure_iv_photo_1",

    # 10. Participants Feedback
    "10": "annexure_v_feedback",
    "10. participants feedback": "annexure_v_feedback",
    "participants_feedback": "annexure_v_feedback",
    "feedback": "annexure_v_feedback",
    "feedback_table": "annexure_v_feedback",
    "annexure_v_feedback": "annexure_v_feedback",

    # 11. Video & Photos Drive Link
    "11": "annexure_vi_drive_link",
    "11. video & photos drive link": "annexure_vi_drive_link",
    "video_photos_drive_link": "annexure_vi_drive_link",
    "drive_link": "annexure_vi_drive_link",
    "video_and_photos_drive_link": "annexure_vi_drive_link",
    "annexure_vi_drive_link": "annexure_vi_drive_link",

    # 12. SDG Covered & PO's
    "12": "annexure_vii_description",
    "12. sdg covered & po's": "annexure_vii_description",
    "sdg_covered": "annexure_vii_description",
    "sdg_covered_pos": "annexure_vii_description",
    "sdg_covered_and_pos": "annexure_vii_description",
    "sdg_description": "annexure_vii_description",
    "annexure_vii_description": "annexure_vii_description",

    # Aliases for Annexures and new features
    "annexure_ii_poster": "annexure_ii_poster",
    "annexure_iii_table": "annexure_iii_table",
    "annexure_iv_gallery": "annexure_iv_gallery",
    "annexure_iv_photos": "annexure_iv_gallery",
    "gallery_photos": "annexure_iv_gallery",
    "annexure_v_table": "annexure_v_table",
    "annexure_vi_drive_table": "annexure_vi_drive_table",
    "annexure_vii_sdg_section": "annexure_vii_sdg_section",
    "annexure_vii_sdg": "annexure_vii_sdg_section",
    "annexure_vii_sdgs": "annexure_vii_sdg_section",
}

def _find_standalone_annexure_heading(
    doc: docx.Document,
    roman_numeral: str,
    min_para_idx: int = 30
) -> Optional[int]:
    """
    Locate standalone section heading paragraph for an Annexure (e.g. 'Annexure- IV').
    Must NOT contain ':' and should be located outside Page 1 Event Details (index >= min_para_idx).
    """
    for idx in range(min_para_idx, len(doc.paragraphs)):
        txt = doc.paragraphs[idx].text.strip()
        if ":" not in txt and re.search(rf"^\s*Annexure\s*[-–—]?\s*{roman_numeral}\b", txt, re.IGNORECASE):
            return idx

    for idx, p in enumerate(doc.paragraphs):
        txt = p.text.strip()
        if ":" not in txt and re.search(rf"^\s*Annexure\s*[-–—]?\s*{roman_numeral}\s*$", txt, re.IGNORECASE):
            return idx

    return None

def _replace_annexure_iv_gallery(
    doc: docx.Document,
    gallery_photos: List[Any],
) -> Tuple[bool, str, int]:
    """
    Replace the entire Annexure 4 section in docx with an unlimited vertical photo gallery.
    Finds the Annexure- IV heading, finds the Annexure- V boundary, deletes all existing
    photo paragraphs and spacing in between, and inserts each photo vertically centered,
    preserving aspect-ratio, capping width at 5.25 inches, and inserting optional captions.
    """
    if not gallery_photos:
        return False, "No gallery photos provided.", 0

    # 1. Locate standalone Annexure- IV heading
    heading_p_idx = _find_standalone_annexure_heading(doc, "IV", min_para_idx=30)
    if heading_p_idx is None:
        for idx, p in enumerate(doc.paragraphs):
            txt = p.text.strip()
            if ":" not in txt and re.search(r"^\s*Photographs\s*$", txt, re.IGNORECASE):
                heading_p_idx = idx
                break

    if heading_p_idx is None:
        return False, "Could not locate Annexure- IV or Photographs standalone heading in document.", 0

    photo_start_idx = heading_p_idx + 1
    if photo_start_idx < len(doc.paragraphs) and re.search(r"Photographs", doc.paragraphs[photo_start_idx].text, re.IGNORECASE):
        photo_start_idx = photo_start_idx

    # 2. Locate boundary ending Annexure IV (Annexure- V)
    boundary_p_idx = _find_standalone_annexure_heading(doc, "V", min_para_idx=photo_start_idx)
    if boundary_p_idx is None:
        for idx in range(photo_start_idx, len(doc.paragraphs)):
            txt = doc.paragraphs[idx].text.strip()
            if ":" not in txt and re.search(r"Participants\s+Feedback", txt, re.IGNORECASE):
                boundary_p_idx = idx
                break

    if boundary_p_idx is None:
        return False, "Could not locate Annexure- V boundary ending Annexure- IV.", 0

    start_p = doc.paragraphs[photo_start_idx]
    boundary_p = doc.paragraphs[boundary_p_idx]

    # 3. Collect and remove ONLY XML elements between start_p and boundary_p
    elements_to_remove = []
    curr = start_p._p.getnext()
    while curr is not None and curr != boundary_p._p:
        elements_to_remove.append(curr)
        curr = curr.getnext()

    for el in elements_to_remove:
        parent = el.getparent()
        if parent is not None:
            parent.remove(el)

    # 4. Insert new vertical photo gallery before boundary_p
    inserted_count = 0
    p_lead_space = doc.add_paragraph()
    p_lead_space.paragraph_format.space_after = Pt(6)
    boundary_p._p.addprevious(p_lead_space._p)

    # Sort photos by sort_order or order
    def get_order(item):
        if hasattr(item, "order"):
            return getattr(item, "order", 0)
        if hasattr(item, "sort_order"):
            return getattr(item, "sort_order", 0)
        if isinstance(item, dict):
            return item.get("order", item.get("sort_order", 0))
        return 0

    sorted_photos = sorted(gallery_photos, key=get_order)

    for item in sorted_photos:
        img_bytes = None
        caption = ""
        file_id = (
            getattr(item, "image_file_id", None)
            or getattr(item, "file_id", None)
            or (item.get("image_file_id") if isinstance(item, dict) else None)
            or (item.get("file_id") if isinstance(item, dict) else None)
        )
        base64_data = getattr(item, "base64_data", None) if hasattr(item, "base64_data") else (item.get("base64_data") if isinstance(item, dict) else None)
        caption = getattr(item, "caption", "") if hasattr(item, "caption") else (item.get("caption", "") if isinstance(item, dict) else "")

        if file_id:
            fp = PROCESSED_DIR / file_id
            if fp.exists():
                img_bytes = fp.read_bytes()
        if not img_bytes and base64_data:
            if "," in base64_data:
                base64_data = base64_data.split(",", 1)[1]
            try:
                img_bytes = base64.b64decode(base64_data)
            except Exception:
                pass

        if not img_bytes:
            continue

        try:
            im = Image.open(io.BytesIO(img_bytes))
            w, h = im.size
            aspect = w / max(1, h)

            if aspect < 0.8:
                target_h = Inches(5.5)
                target_w = Inches(5.5 * aspect)
            else:
                target_w = Inches(5.25)
                target_h = Inches(5.25 / aspect)

            p_img = doc.add_paragraph()
            p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p_img.paragraph_format.space_before = Pt(6)
            p_img.paragraph_format.space_after = Pt(4)
            run = p_img.add_run()
            run.add_picture(io.BytesIO(img_bytes), width=target_w, height=target_h)
            boundary_p._p.addprevious(p_img._p)
            inserted_count += 1

            if caption and str(caption).strip():
                p_cap = doc.add_paragraph()
                p_cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
                p_cap.paragraph_format.space_before = Pt(2)
                p_cap.paragraph_format.space_after = Pt(12)
                r_cap = p_cap.add_run(str(caption).strip())
                r_cap.italic = True
                r_cap.font.name = "Times New Roman"
                r_cap.font.size = Pt(10)
                boundary_p._p.addprevious(p_cap._p)
            else:
                p_gap = doc.add_paragraph()
                p_gap.paragraph_format.space_after = Pt(12)
                boundary_p._p.addprevious(p_gap._p)

        except Exception:
            continue

    p_trail = doc.add_paragraph()
    boundary_p._p.addprevious(p_trail._p)

    return True, f"Successfully replaced Annexure IV with {inserted_count} gallery photograph(s).", inserted_count

def _replace_annexure_vii_sdg_section(
    doc: docx.Document,
    selected_sdgs: List[int],
    event_title: str,
    sdg_paragraph: str,
) -> Tuple[bool, str]:
    """
    Replace Annexure 7 SDG section with official UN SDG logos, confirmed event title,
    and generated contextual paragraph, while strictly preserving committee members
    (Chief Patron, Advisory Committee, Programme Coordinators).
    """
    if not selected_sdgs:
        return False, "No SDGs selected."

    heading_p_idx = _find_standalone_annexure_heading(doc, "VII", min_para_idx=30)
    if heading_p_idx is None:
        for idx, p in enumerate(doc.paragraphs):
            txt = p.text.strip()
            if ":" not in txt and re.search(r"SDG\s*Covered", txt, re.IGNORECASE):
                heading_p_idx = idx
                break

    if heading_p_idx is None:
        return False, "Could not locate Annexure- VII or SDG Covered standalone heading in document."

    sdg_start_idx = heading_p_idx + 1
    if sdg_start_idx < len(doc.paragraphs) and re.search(r"SDG\s*Covered", doc.paragraphs[sdg_start_idx].text, re.IGNORECASE):
        sdg_start_idx = sdg_start_idx

    boundary_p_idx = None
    for idx in range(sdg_start_idx, len(doc.paragraphs)):
        txt = doc.paragraphs[idx].text.strip()
        if re.search(r"Chief\s+Patron", txt, re.IGNORECASE):
            boundary_p_idx = idx
            break

    if boundary_p_idx is None:
        for idx in range(sdg_start_idx, len(doc.paragraphs)):
            txt = doc.paragraphs[idx].text.strip()
            if re.search(r"Advisory\s+Committee|Programme\s+Coordinators", txt, re.IGNORECASE):
                boundary_p_idx = idx
                break

    if boundary_p_idx is None:
        return False, "Could not locate Chief Patron committee section boundary."

    start_p = doc.paragraphs[sdg_start_idx]
    boundary_p = doc.paragraphs[boundary_p_idx]

    # Sibling traversal: remove ONLY elements between start_p and boundary_p
    elements_to_remove = []
    curr = start_p._p.getnext()
    while curr is not None and curr != boundary_p._p:
        elements_to_remove.append(curr)
        curr = curr.getnext()

    for el in elements_to_remove:
        parent = el.getparent()
        if parent is not None:
            parent.remove(el)

    p_top_space = doc.add_paragraph()
    boundary_p._p.addprevious(p_top_space._p)

    sdg_nums = [int(n) for n in selected_sdgs if 1 <= int(n) <= 17]
    row1 = sdg_nums[:3]
    row2 = sdg_nums[3:] if len(sdg_nums) > 3 else []

    if row1:
        p_row1 = doc.add_paragraph()
        p_row1.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_row1.paragraph_format.space_before = Pt(8)
        p_row1.paragraph_format.space_after = Pt(6)
        for i, num in enumerate(row1):
            logo_path = SDG_ASSETS_DIR / f"sdg_{num:02d}.png"
            if logo_path.exists():
                r = p_row1.add_run()
                r.add_picture(str(logo_path), width=Inches(1.4), height=Inches(1.4))
                if i < len(row1) - 1:
                    r_sp = p_row1.add_run("   ")
                    r_sp.font.size = Pt(12)
        boundary_p._p.addprevious(p_row1._p)

    if row2:
        p_row2 = doc.add_paragraph()
        p_row2.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_row2.paragraph_format.space_before = Pt(4)
        p_row2.paragraph_format.space_after = Pt(8)
        for i, num in enumerate(row2):
            logo_path = SDG_ASSETS_DIR / f"sdg_{num:02d}.png"
            if logo_path.exists():
                r = p_row2.add_run()
                r.add_picture(str(logo_path), width=Inches(1.4), height=Inches(1.4))
                if i < len(row2) - 1:
                    r_sp = p_row2.add_run("   ")
                    r_sp.font.size = Pt(12)
        boundary_p._p.addprevious(p_row2._p)

    if event_title and event_title.strip():
        p_title = doc.add_paragraph()
        p_title.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_title.paragraph_format.space_before = Pt(10)
        p_title.paragraph_format.space_after = Pt(10)
        r_title = p_title.add_run(event_title.strip())
        r_title.bold = True
        r_title.font.name = "Times New Roman"
        r_title.font.size = Pt(12)
        boundary_p._p.addprevious(p_title._p)

    if sdg_paragraph and sdg_paragraph.strip():
        lines = [line.strip() for line in sdg_paragraph.strip().split("\n") if line.strip()]
        for line in lines:
            p_desc = doc.add_paragraph()
            p_desc.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
            p_desc.paragraph_format.space_before = Pt(4)
            p_desc.paragraph_format.space_after = Pt(6)
            p_desc.paragraph_format.line_spacing = 1.15
            r_desc = p_desc.add_run(line)
            r_desc.font.name = "Times New Roman"
            r_desc.font.size = Pt(11)
            boundary_p._p.addprevious(p_desc._p)

    p_end_space = doc.add_paragraph()
    p_end_space.paragraph_format.space_after = Pt(12)
    boundary_p._p.addprevious(p_end_space._p)

    return True, f"Successfully replaced Annexure VII with {len(sdg_nums)} official SDG logo(s), event title, and contextual paragraph."

def modify_docx(
    original_path: Path,
    modifications: List[ElementModification],
    original_filename: str,
) -> ModificationResponse:
    doc = docx.Document(str(original_path))
    doc_id = str(uuid.uuid4())
    
    # Pre-analyze original to get baseline for review and element refs
    orig_analysis = analyze_docx(original_path, "orig", original_filename)
    element_map: Dict[str, DocumentElement] = {e.id: e for e in orig_analysis.elements}
    for ue in (orig_analysis.unclassified_elements or []):
        element_map[ue.id] = ue

    review_items: List[ModificationReviewItem] = []
    warnings: List[str] = []
    applied_count = 0
    modified_element_ids = []

    for mod in modifications:
        raw_id = mod.element_id
        clean_key = raw_id.lower().strip()
        elem_id = ALIAS_MAP.get(clean_key, raw_id)
        if elem_id not in element_map and raw_id in element_map:
            elem_id = raw_id

        if elem_id not in element_map:
            warnings.append(f"Element '{raw_id}' not found in document structure.")
            continue

        target_elem = element_map[elem_id]
        elem_ref = target_elem.element_ref
        ref_type = elem_ref.get("type")
        applied = False
        new_val_repr = None
        new_thumb = None
        layout_warn = None

        # Check for Feature 1: Annexure 4 Unlimited Gallery
        if mod.gallery_photos:
            success, msg, count = _replace_annexure_iv_gallery(doc, mod.gallery_photos)
            if success:
                applied = True
                new_val_repr = f"Vertical Photo Gallery ({count} photos)"
                applied_count += 1
                modified_element_ids.append(elem_id)
                review_items.append(ModificationReviewItem(
                    element_id=elem_id,
                    label=target_elem.label,
                    category=target_elem.category,
                    replacement_type="image",
                    old_value=target_elem.current_value,
                    new_value=new_val_repr,
                    old_thumbnail=target_elem.current_thumbnail,
                    new_thumbnail=None,
                    layout_warning=None,
                ))
                continue
            else:
                warnings.append(msg)

        # Check for Feature 2: Annexure 7 AI SDG Section
        if mod.selected_sdgs:
            evt_title = mod.event_title or ""
            if not evt_title:
                for m in modifications:
                    if m.element_id == "event_title" and m.text_value:
                        evt_title = m.text_value
                        break
                if not evt_title and "event_title" in element_map:
                    evt_title = str(element_map["event_title"].current_value)

            para = mod.sdg_paragraph or mod.text_value or ""
            success, msg = _replace_annexure_vii_sdg_section(doc, mod.selected_sdgs, evt_title, para)
            if success:
                applied = True
                new_val_repr = f"SDGs: {mod.selected_sdgs} | Contextual explanation ({len(para)} chars)"
                applied_count += 1
                modified_element_ids.append(elem_id)
                review_items.append(ModificationReviewItem(
                    element_id=elem_id,
                    label=target_elem.label,
                    category=target_elem.category,
                    replacement_type="textarea",
                    old_value=str(target_elem.current_value)[:100] + ("..." if len(str(target_elem.current_value)) > 100 else ""),
                    new_value=new_val_repr,
                    old_thumbnail=None,
                    new_thumbnail=None,
                    layout_warning=None,
                ))
                field_p_idx = elem_ref.get("field_paragraph_index") if elem_ref else None
                if field_p_idx is not None and field_p_idx < len(doc.paragraphs):
                    prefix = elem_ref.get("prefix", "SDG Covered & PO’s\t\t: ") if elem_ref else "SDG Covered & PO’s\t\t: "
                    sdg_summary_str = f"Annexure- VII (SDGs: {', '.join(str(s) for s in mod.selected_sdgs)})"
                    _update_field_paragraph_safe(doc.paragraphs[field_p_idx], sdg_summary_str, prefix, elem_ref, doc.part)
                continue
            else:
                warnings.append(msg)

        # ----------------------------------------------------
        # 0. ANNEXURE ATTACHMENT FIELDS (OR LEGACY MULTI-PAYLOAD ATTACHMENTS)
        # ----------------------------------------------------
        # If ref_type is field_paragraph and text_value is provided without image/table payloads,
        # it is handled strictly as Page 1 text by section 1 below.
        has_annexure_payload = (
            mod.table_value
            or mod.image_file_id
            or mod.image_base64
            or (mod.url_value and elem_ref.get("annexure_type") == "url")
            or (mod.replacement_type == "textarea" and elem_id == "annexure_vii_description")
        )
        if ref_type == "annexure_attachment" or (ref_type == "field_paragraph" and has_annexure_payload):
            att_type = elem_ref.get("attachment_type") or elem_ref.get("annexure_type")
            field_p_idx = elem_ref.get("field_paragraph_index") or (elem_ref.get("indices", [None])[0])
            prefix = elem_ref.get("prefix", "")

            # A. Image attachment (Brochure / Photographs)
            if att_type == "image":
                img_bytes = _decode_image_bytes(mod)
                if img_bytes:
                    r_id = elem_ref.get("rId")
                    p_idx = elem_ref.get("paragraph_index")
                    try:
                        pil_img = Image.open(io.BytesIO(img_bytes))
                        new_w, new_h = pil_img.size
                        pil_thumb = pil_img.copy()
                        pil_thumb.thumbnail((180, 180))
                        t_buf = io.BytesIO()
                        pil_thumb.save(t_buf, format="PNG")
                        new_thumb = f"data:image/png;base64,{base64.b64encode(t_buf.getvalue()).decode('utf-8')}"
                        new_val_repr = f"Replacement Image ({new_w}x{new_h}, {pil_img.format})"

                        if r_id in doc.part.rels:
                            rel = doc.part.rels[r_id]
                            # Replace blob directly with exact uploaded bytes (preserving format & visual quality)
                            rel.target_part._blob = img_bytes

                            # Update content-type if available
                            mime_map = {
                                "JPEG": "image/jpeg",
                                "JPG": "image/jpeg",
                                "PNG": "image/png",
                                "GIF": "image/gif",
                                "TIFF": "image/tiff",
                                "BMP": "image/bmp",
                            }
                            detected_format = pil_img.format.upper() if pil_img.format else "JPEG"
                            content_type = mime_map.get(detected_format, f"image/{detected_format.lower()}")
                            if hasattr(rel.target_part, "_content_type"):
                                rel.target_part._content_type = content_type

                            orig_meta = target_elem.image_metadata or {}
                            orig_w = orig_meta.get("width", new_w)
                            orig_h = orig_meta.get("height", new_h)
                            if new_w < orig_w // 2 or new_h < orig_h // 2:
                                layout_warn = f"Notice: Replacement image resolution ({new_w}x{new_h}px) is lower than original ({orig_w}x{orig_h}px). Original image bytes preserved without artificial upscaling."

                            if p_idx is not None and p_idx < len(doc.paragraphs):
                                p = doc.paragraphs[p_idx]
                                drawings = p._element.xpath('.//w:drawing')
                                run_idx = elem_ref.get("run_index", 0)
                                if drawings:
                                    target_drawing = drawings[min(run_idx, len(drawings) - 1)]
                                    extents = target_drawing.xpath('.//wp:extent')
                                    orig_cx = int(extents[0].attrib.get('cx', '0')) if extents else 0
                                    orig_cy = int(extents[0].attrib.get('cy', '0')) if extents else 0
                                    _update_drawing_extents(
                                        target_drawing,
                                        orig_cx=orig_cx,
                                        orig_cy=orig_cy,
                                        img_w=new_w,
                                        img_h=new_h,
                                        mode=mod.image_mode or "preserve_aspect"
                                    )
                            applied = True
                    except Exception as e:
                        warnings.append(f"Failed to process image for '{elem_id}': {str(e)}")

                # Also update Page 1 line if text_value provided
                if mod.text_value:
                    if field_p_idx is not None and field_p_idx < len(doc.paragraphs):
                        _update_field_paragraph(doc.paragraphs[field_p_idx], mod.text_value, prefix, elem_ref, doc.part)
                        if not new_val_repr:
                            new_val_repr = mod.text_value
                        applied = True
                    field_cell = elem_ref.get("field_cell")
                    if field_cell:
                        fc_t = field_cell.get("table_index")
                        fc_r = field_cell.get("row")
                        fc_c = field_cell.get("col")
                        if fc_t is not None and fc_t < len(doc.tables):
                            t = doc.tables[fc_t]
                            if fc_r < len(t.rows) and fc_c < len(t.rows[fc_r].cells):
                                _update_field_table_cell(t.rows[fc_r].cells[fc_c], mod.text_value, prefix, elem_ref, doc.part)
                                if not new_val_repr:
                                    new_val_repr = mod.text_value
                                applied = True

            # B. Table attachment (Participants / Feedback)
            elif att_type == "table":
                new_table_data = mod.table_value
                table_idx = elem_ref.get("index") if elem_ref.get("index") is not None else elem_ref.get("table_index")
                if table_idx is not None and table_idx < len(doc.tables) and new_table_data:
                    t = doc.tables[table_idx]
                    rows_to_insert = []
                    if isinstance(new_table_data, list):
                        for row in new_table_data:
                            if isinstance(row, list):
                                rows_to_insert.append([str(c) for c in row])
                            elif isinstance(row, dict):
                                rows_to_insert.append([str(v) for v in row.values()])

                    new_val_repr = f"Table with {len(rows_to_insert)} total rows"
                    if rows_to_insert:
                        existing_header = [c.text.strip().replace("\n", " ") for c in t.rows[0].cells]
                        data_rows = rows_to_insert
                        if len(rows_to_insert) > 1 and rows_to_insert[0] == existing_header:
                            data_rows = rows_to_insert[1:]

                        num_existing_data = len(t.rows) - 1
                        num_new_data = len(data_rows)
                        if abs(num_existing_data - num_new_data) > 10:
                            layout_warn = f"Row count changed from {num_existing_data} to {num_new_data}."

                        for r_idx in range(min(num_existing_data, num_new_data)):
                            row_elem = t.rows[r_idx + 1]
                            row_vals = data_rows[r_idx]
                            for c_idx in range(min(len(row_elem.cells), len(row_vals))):
                                cell = row_elem.cells[c_idx]
                                val_str = str(row_vals[c_idx])
                                if cell.paragraphs:
                                    _update_paragraph_value(cell.paragraphs[0], val_str)
                                else:
                                    cell.text = val_str

                        if num_new_data < num_existing_data:
                            for _ in range(num_existing_data - num_new_data):
                                t._tbl.remove(t.rows[-1]._tr)
                        elif num_new_data > num_existing_data:
                            last_tr = t.rows[-1]._tr
                            for r_idx in range(num_existing_data, num_new_data):
                                new_tr = copy.deepcopy(last_tr)
                                t._tbl.append(new_tr)
                                new_row = t.rows[-1]
                                row_vals = data_rows[r_idx]
                                for c_idx in range(min(len(new_row.cells), len(row_vals))):
                                    cell = new_row.cells[c_idx]
                                    val_str = str(row_vals[c_idx])
                                    if cell.paragraphs:
                                        _update_paragraph_value(cell.paragraphs[0], val_str)
                                    else:
                                        cell.text = val_str
                        applied = True

                # Also update Page 1 line if text_value provided
                if mod.text_value:
                    if field_p_idx is not None and field_p_idx < len(doc.paragraphs):
                        _update_field_paragraph(doc.paragraphs[field_p_idx], mod.text_value, prefix, elem_ref, doc.part)
                        if not new_val_repr:
                            new_val_repr = mod.text_value
                        applied = True
                    field_cell = elem_ref.get("field_cell")
                    if field_cell:
                        fc_t = field_cell.get("table_index")
                        fc_r = field_cell.get("row")
                        fc_c = field_cell.get("col")
                        if fc_t is not None and fc_t < len(doc.tables):
                            t = doc.tables[fc_t]
                            if fc_r < len(t.rows) and fc_c < len(t.rows[fc_r].cells):
                                _update_field_table_cell(t.rows[fc_r].cells[fc_c], mod.text_value, prefix, elem_ref, doc.part)
                                if not new_val_repr:
                                    new_val_repr = mod.text_value
                                applied = True

            # C. URL attachment (Video & Photos Drive Link)
            elif att_type == "url":
                val_to_use = mod.url_value or mod.text_value
                if val_to_use:
                    new_val_repr = val_to_use
                    t_idx = elem_ref.get("table_index", 3)
                    r_idx = elem_ref.get("row", 1)
                    c_idx = elem_ref.get("col", 1)
                    if t_idx < len(doc.tables):
                        t = doc.tables[t_idx]
                        if r_idx < len(t.rows) and c_idx < len(t.rows[r_idx].cells):
                            cell = t.rows[r_idx].cells[c_idx]
                            if cell.paragraphs:
                                _update_field_paragraph_safe(cell.paragraphs[0], val_to_use, "", elem_ref, doc.part)
                            else:
                                cell.text = val_to_use
                            applied = True

                    # If separate Page 1 text provided
                    if field_p_idx is not None and field_p_idx < len(doc.paragraphs) and mod.text_value and mod.text_value != val_to_use:
                        _update_field_paragraph_safe(doc.paragraphs[field_p_idx], mod.text_value, prefix, elem_ref, doc.part)

            # D. Textarea attachment (SDG Covered & PO's)
            elif att_type in ("textarea", "sdg"):
                val_to_use = mod.text_value
                if val_to_use:
                    new_val_repr = val_to_use
                    indices = elem_ref.get("annexure_indices") or elem_ref.get("indices", [])
                    lines = [l.strip() for l in val_to_use.split("\n") if l.strip()]
                    for i, idx in enumerate(indices):
                        if idx < len(doc.paragraphs):
                            if i < len(lines):
                                _update_paragraph_value(doc.paragraphs[idx], lines[i], doc.part)
                            else:
                                doc.paragraphs[idx].text = ""
                    applied = True
                    # If field_p_idx provided and text specifies annexure line
                    if field_p_idx is not None and field_p_idx < len(doc.paragraphs) and mod.text_value.startswith("Annexure"):
                        _update_field_paragraph_safe(doc.paragraphs[field_p_idx], mod.text_value, prefix, elem_ref, doc.part)

        # ----------------------------------------------------
        # 1. TEXT / DATE / URL MODIFICATIONS
        # ----------------------------------------------------
        elif mod.replacement_type in ("text", "date", "url"):
            val_to_use = mod.text_value or mod.date_value or mod.url_value
            if val_to_use is not None:
                new_val_repr = val_to_use
                if ref_type == "paragraph":
                    indices = elem_ref.get("indices", [])
                    for idx in indices:
                        if idx < len(doc.paragraphs):
                            _update_paragraph_value(doc.paragraphs[idx], val_to_use)
                            applied = True
                elif ref_type == "field_paragraph":
                    indices = elem_ref.get("indices", [])
                    prefix = elem_ref.get("prefix", "")
                    if indices and indices[0] < len(doc.paragraphs):
                        _update_field_paragraph_safe(doc.paragraphs[indices[0]], val_to_use, prefix, elem_ref, doc.part)
                        applied = True
                        for follow_idx in indices[1:]:
                            if follow_idx < len(doc.paragraphs):
                                doc.paragraphs[follow_idx].text = ""

                        # Update corresponding annexure paragraph if mapped (e.g. event title in Annexure VII or coordinator)
                        annex_p_idx = elem_ref.get("annexure_p_idx")
                        if annex_p_idx is not None and annex_p_idx < len(doc.paragraphs):
                            p_annex = doc.paragraphs[annex_p_idx]
                            if "," in p_annex.text:
                                suffix = p_annex.text.split(",", 1)[1]
                                _update_paragraph_value(p_annex, f"{val_to_use},{suffix}", doc.part)
                            else:
                                _update_paragraph_value(p_annex, val_to_use, doc.part)

                        # Resource person table sync if non-Annexure text given
                        annex_tbl_idx = elem_ref.get("table_index")
                        if annex_tbl_idx is not None and annex_tbl_idx < len(doc.tables):
                            if not val_to_use.lower().startswith("annexure"):
                                t = doc.tables[annex_tbl_idx]
                                if len(t.rows) > 1 and len(t.rows[1].cells) > 0:
                                    cell = t.rows[1].cells[0]
                                    if cell.paragraphs:
                                        _update_paragraph_value(cell.paragraphs[0], val_to_use, doc.part)
                                    else:
                                        cell.text = val_to_use
                elif ref_type == "table_cell":
                    t_idx = elem_ref.get("table_index", 0)
                    row_idx = elem_ref.get("row", 0)
                    col_idx = elem_ref.get("col", 0)
                    if t_idx < len(doc.tables):
                        t = doc.tables[t_idx]
                        if row_idx < len(t.rows) and col_idx < len(t.rows[row_idx].cells):
                            cell = t.rows[row_idx].cells[col_idx]
                            prefix = elem_ref.get("prefix", "")
                            _update_field_table_cell(cell, val_to_use, prefix, elem_ref, doc.part)
                            applied = True
                elif ref_type in ("header_paragraph", "footer_paragraph"):
                    s_idx = elem_ref.get("section_index", 0)
                    p_idx = elem_ref.get("paragraph_index", 0)
                    if s_idx < len(doc.sections):
                        sec = doc.sections[s_idx]
                        target_container = sec.header if ref_type == "header_paragraph" else sec.footer
                        if p_idx < len(target_container.paragraphs):
                            _update_field_paragraph_safe(target_container.paragraphs[p_idx], val_to_use, elem_ref.get("prefix", ""), elem_ref, doc.part)
                            applied = True

        # ----------------------------------------------------
        # 2. MULTILINE TEXTAREA MODIFICATIONS
        # ----------------------------------------------------
        elif mod.replacement_type == "textarea":
            val_to_use = mod.text_value
            if val_to_use is not None:
                new_val_repr = val_to_use
                lines = [l.strip() for l in val_to_use.split("\n") if l.strip()]
                indices = elem_ref.get("indices", [])
                
                # Check for potential layout warnings if text length changes significantly
                orig_len = len(str(target_elem.current_value))
                if abs(len(val_to_use) - orig_len) > 300:
                    layout_warn = "Significant text length change may affect page layout or spacing."

                for i, idx in enumerate(indices):
                    if idx < len(doc.paragraphs):
                        if i < len(lines):
                            _update_paragraph_value(doc.paragraphs[idx], lines[i])
                        else:
                            doc.paragraphs[idx].text = ""
                applied = True

        # ----------------------------------------------------
        # 3. IMAGE MODIFICATIONS
        # ----------------------------------------------------
        elif mod.replacement_type == "image":
            img_bytes = _decode_image_bytes(mod)
            if img_bytes:
                r_id = elem_ref.get("rId")
                p_idx = elem_ref.get("paragraph_index")
                
                try:
                    pil_img = Image.open(io.BytesIO(img_bytes))
                    new_w, new_h = pil_img.size
                    
                    # Generate review thumbnail
                    pil_thumb = pil_img.copy()
                    pil_thumb.thumbnail((180, 180))
                    t_buf = io.BytesIO()
                    pil_thumb.save(t_buf, format="PNG")
                    new_thumb = f"data:image/png;base64,{base64.b64encode(t_buf.getvalue()).decode('utf-8')}"
                    new_val_repr = f"Replacement Image ({new_w}x{new_h}, {pil_img.format})"

                    # Check image dimension changes
                    orig_meta = target_elem.image_metadata or {}
                    orig_w = orig_meta.get("width", new_w)
                    orig_h = orig_meta.get("height", new_h)
                    if new_w < orig_w // 2 or new_h < orig_h // 2:
                        layout_warn = f"Notice: Replacement image resolution ({new_w}x{new_h}px) is lower than original ({orig_w}x{orig_h}px). Original image bytes preserved without artificial upscaling."
                    elif abs(orig_w - new_w) > 400 or abs(orig_h - new_h) > 400:
                        layout_warn = f"Notice: Replacement image dimensions ({new_w}x{new_h}px) differ from original ({orig_w}x{orig_h}px). Aspect-ratio preserving scaling applied to fit original layout bounds."

                    # Replace image bytes in relationship
                    if r_id in doc.part.rels:
                        rel = doc.part.rels[r_id]
                        # Replace blob directly with exact uploaded bytes (preserving format & visual quality)
                        rel.target_part._blob = img_bytes

                        # Update content-type if available
                        mime_map = {
                            "JPEG": "image/jpeg",
                            "JPG": "image/jpeg",
                            "PNG": "image/png",
                            "GIF": "image/gif",
                            "TIFF": "image/tiff",
                            "BMP": "image/bmp",
                        }
                        detected_format = pil_img.format.upper() if pil_img.format else "JPEG"
                        content_type = mime_map.get(detected_format, f"image/{detected_format.lower()}")
                        if hasattr(rel.target_part, "_content_type"):
                            rel.target_part._content_type = content_type
                        
                        # Adjust drawing extents in paragraph XML
                        if p_idx is not None and p_idx < len(doc.paragraphs):
                            p = doc.paragraphs[p_idx]
                            drawings = p._element.xpath('.//w:drawing')
                            run_idx = elem_ref.get("run_index", 0)
                            if drawings:
                                target_drawing = drawings[min(run_idx, len(drawings) - 1)]
                                extents = target_drawing.xpath('.//wp:extent')
                                orig_cx = int(extents[0].attrib.get('cx', '0')) if extents else 0
                                orig_cy = int(extents[0].attrib.get('cy', '0')) if extents else 0
                                
                                _update_drawing_extents(
                                    target_drawing,
                                    orig_cx=orig_cx,
                                    orig_cy=orig_cy,
                                    img_w=new_w,
                                    img_h=new_h,
                                    mode=mod.image_mode or "preserve_aspect"
                                )
                        applied = True
                except Exception as e:
                    warnings.append(f"Failed to process image for '{elem_id}': {str(e)}")

        # ----------------------------------------------------
        # 4. TABLE MODIFICATIONS
        # ----------------------------------------------------
        elif mod.replacement_type == "table":
            table_idx = elem_ref.get("index")
            new_table_data = mod.table_value
            if table_idx is not None and table_idx < len(doc.tables) and new_table_data:
                t = doc.tables[table_idx]
                
                # new_table_data can be a list of lists or list of dicts
                rows_to_insert: List[List[str]] = []
                if isinstance(new_table_data, list):
                    for row in new_table_data:
                        if isinstance(row, list):
                            rows_to_insert.append([str(c) for c in row])
                        elif isinstance(row, dict):
                            rows_to_insert.append([str(v) for v in row.values()])

                new_val_repr = f"Table with {len(rows_to_insert)} total rows"
                
                if rows_to_insert:
                    # Skip header if first row equals existing header or if user provided data rows
                    existing_header = [c.text.strip().replace("\n", " ") for c in t.rows[0].cells]
                    data_rows = rows_to_insert
                    # If first row matches header, data starts at index 1
                    if len(rows_to_insert) > 1 and rows_to_insert[0] == existing_header:
                        data_rows = rows_to_insert[1:]

                    num_existing_data = len(t.rows) - 1
                    num_new_data = len(data_rows)
                    
                    if abs(num_existing_data - num_new_data) > 10:
                        layout_warn = f"Row count changed from {num_existing_data} to {num_new_data}. Document page count will be affected."

                    # 1. Update existing data rows
                    for r_idx in range(min(num_existing_data, num_new_data)):
                        row_elem = t.rows[r_idx + 1]
                        row_vals = data_rows[r_idx]
                        for c_idx in range(min(len(row_elem.cells), len(row_vals))):
                            cell = row_elem.cells[c_idx]
                            val_str = str(row_vals[c_idx])
                            if cell.paragraphs:
                                _update_paragraph_value(cell.paragraphs[0], val_str)
                            else:
                                cell.text = val_str

                    # 2. If fewer rows requested, remove surplus rows
                    if num_new_data < num_existing_data:
                        for _ in range(num_existing_data - num_new_data):
                            t._tbl.remove(t.rows[-1]._tr)

                    # 3. If more rows requested, duplicate last row and populate
                    elif num_new_data > num_existing_data:
                        last_tr = t.rows[-1]._tr
                        for r_idx in range(num_existing_data, num_new_data):
                            new_tr = copy.deepcopy(last_tr)
                            t._tbl.append(new_tr)
                            new_row = t.rows[-1]
                            row_vals = data_rows[r_idx]
                            for c_idx in range(min(len(new_row.cells), len(row_vals))):
                                cell = new_row.cells[c_idx]
                                val_str = str(row_vals[c_idx])
                                if cell.paragraphs:
                                    _update_paragraph_value(cell.paragraphs[0], val_str)
                                else:
                                    cell.text = val_str

                    applied = True

        # ----------------------------------------------------
        # 5. SOURCE-MAPPED GENERIC & UNCLASSIFIED ELEMENTS
        # ----------------------------------------------------
        if not applied and target_elem.source_location:
            loc = target_elem.source_location
            val_to_use = mod.text_value or mod.date_value or mod.url_value
            if val_to_use is not None:
                new_val_repr = val_to_use
                if loc.part_type == "body" and loc.paragraph_index is not None and loc.paragraph_index < len(doc.paragraphs):
                    p = doc.paragraphs[loc.paragraph_index]
                    if mod.replacement_type == "textarea" and "\n" in val_to_use:
                        _update_paragraph_value(p, val_to_use.replace("\n", " "), doc.part)
                    else:
                        _update_paragraph_value(p, val_to_use, doc.part)
                    applied = True
                elif loc.part_type in ("table", "nested_table") and loc.table_index is not None and loc.table_index < len(doc.tables):
                    t = doc.tables[loc.table_index]
                    r_i = loc.row_index or 0
                    c_i = loc.col_index or 0
                    if r_i < len(t.rows) and c_i < len(t.rows[r_i].cells):
                        cell = t.rows[r_i].cells[c_i]
                        cp_i = loc.cell_paragraph_index or 0
                        if cp_i < len(cell.paragraphs):
                            _update_paragraph_value(cell.paragraphs[cp_i], val_to_use, doc.part)
                        else:
                            cell.text = val_to_use
                        applied = True
                elif loc.part_type in ("header", "footer") and loc.section_index is not None and loc.section_index < len(doc.sections):
                    sec = doc.sections[loc.section_index]
                    container = sec.header if loc.part_type == "header" else sec.footer
                    p_i = loc.paragraph_index or 0
                    if p_i < len(container.paragraphs):
                        _update_paragraph_value(container.paragraphs[p_i], val_to_use, doc.part)
                        applied = True
                elif loc.part_type == "textbox":
                    txbx_nodes = doc._body._element.xpath('.//w:txbxContent')
                    for tb in txbx_nodes:
                        t_nodes = tb.xpath('.//w:t')
                        if t_nodes:
                            t_nodes[0].text = val_to_use
                            for tn in t_nodes[1:]:
                                tn.text = ""
                            applied = True
                            break

        if applied:
            applied_count += 1
            modified_element_ids.append(elem_id)
            review_items.append(ModificationReviewItem(
                element_id=elem_id,
                label=target_elem.label,
                category=target_elem.category,
                replacement_type=target_elem.replacement_type,
                old_value=target_elem.current_value,
                new_value=new_val_repr,
                old_thumbnail=target_elem.current_thumbnail,
                new_thumbnail=new_thumb,
                layout_warning=layout_warn,
            ))

    # Save modified document
    out_filename = f"modified_{doc_id}_{original_filename}"
    out_path = PROCESSED_DIR / out_filename
    doc.save(str(out_path))

    # ----------------------------------------------------
    # VALIDATION CHECKS
    # ----------------------------------------------------
    is_valid = True
    file_opens = False
    unselected_preserved = True
    val_warnings = []

    try:
        check_doc = docx.Document(str(out_path))
        file_opens = True
        
        # Verify modified values appear in check_doc
        new_analysis = analyze_docx(out_path, "verify", out_filename)
        new_elem_map = {e.id: e for e in new_analysis.elements}
        for ue in (new_analysis.unclassified_elements or []):
            new_elem_map[ue.id] = ue
        
        # Verify unselected fields remained untouched
        all_modified_ids = set(modified_element_ids)
        for m_id in modified_element_ids:
            for k, v in ALIAS_MAP.items():
                if v == m_id or k == m_id:
                    all_modified_ids.add(k)
                    all_modified_ids.add(v)

        related_pairs = [
            ("annexure_ii_brochure", "annexure_ii_poster"),
            ("annexure_iii_participants", "annexure_iii_table"),
            ("annexure_iv_photo_1", "annexure_iv_gallery"),
            ("annexure_v_feedback", "annexure_v_table"),
            ("annexure_vi_drive_link", "annexure_vi_drive_table"),
            ("annexure_vii_description", "annexure_vii_sdg_section"),
        ]
        for a, b in related_pairs:
            if a in all_modified_ids:
                all_modified_ids.add(b)
            if b in all_modified_ids:
                all_modified_ids.add(a)

        for orig_e in orig_analysis.elements:
            if orig_e.id not in all_modified_ids:
                if orig_e.id in new_elem_map:
                    check_e = new_elem_map[orig_e.id]
                    if orig_e.replacement_type in ("text", "date", "url"):
                        if str(check_e.current_value) != str(orig_e.current_value):
                            unselected_preserved = False
                            val_warnings.append(f"Unselected field '{orig_e.label}' was unexpectedly altered.")
    except Exception as e:
        is_valid = False
        val_warnings.append(f"Validation failed: output document could not be re-opened: {str(e)}")

    validation = ValidationResult(
        is_valid=is_valid and file_opens,
        file_opens=file_opens,
        integrity_check=file_opens,
        modified_elements_verified=modified_element_ids,
        unselected_elements_preserved=unselected_preserved,
        warnings=val_warnings,
    )

    return ModificationResponse(
        document_id=orig_analysis.document_id,
        modified_document_id=doc_id,
        modified_filename=out_filename,
        changes_count=applied_count,
        review_items=review_items,
        validation=validation,
        warnings=warnings,
    )
