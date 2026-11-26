from __future__ import annotations
import io, os, re, uuid, shutil
from datetime import datetime
from pathlib import Path
from typing import Any, List, Tuple, Optional

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT
from docx.shared import Inches, Pt
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from copy import deepcopy
import re as _re
from PIL import Image
from backend.core.config import PROCESSED_DIR

import tempfile

BASE_DIR = Path(__file__).resolve().parent.parent.parent
SAMPLE_DOC = BASE_DIR / "sample" / "Idea to Complete Electronics Product Development Lifecycle report.docx"
if os.environ.get("VERCEL"):
    OUTPUT_DIR = Path(tempfile.gettempdir()) / "event_report_edits"
else:
    OUTPUT_DIR = BASE_DIR / "processed" / "event_report_edits"
SDG_LOGO_DIR = BASE_DIR / "backend" / "assets" / "sdg_logos"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

CONTENT_MAX_WIDTH_IN = 6.0  # usable width for centered images

# ---------- helpers ----------
def _strip_numpr(p):
    pPr = p._p.pPr
    if pPr is not None:
        for el in pPr.findall(qn('w:numPr')):
            pPr.remove(el)

def _clean_leading_num(text):
    return _re.sub(r'^\s*\d+\s*[.)]?\s*', '', text or '').strip()

def _apply_aligned_list_format(p, number, label, value, tab_in=4.0):
    _strip_numpr(p)
    # wipe existing runs
    for r in list(p.runs):
        r._element.getparent().remove(r._element)
    pf = p.paragraph_format
    # uniform vertical rhythm (kills the "Department sits higher" glitch)
    pf.space_before = Pt(3)
    pf.space_after  = Pt(3)
    pf.line_spacing = 1.15
    pf.left_indent  = Inches(0.0)
    # exactly ONE left tab stop shared by every row -> colon column is identical
    ts = pf.tab_stops
    ts.clear_all()
    ts.add_tab_stop(Inches(tab_in), WD_TAB_ALIGNMENT.LEFT)
    # build: "N.  Label"  <TAB>  ":  Value"
    r1 = p.add_run(f"{number}.  {label}")
    r1.bold = True
    r1.font.name = "Times New Roman"
    r1.font.size = Pt(12)
    p.add_run("\t")
    r2 = p.add_run(f":  {value}")
    r2.bold = False
    r2.font.name = "Times New Roman"
    r2.font.size = Pt(12)

def _apply_list_format(p, text):
    _strip_numpr(p)
    _set_para_text(p, text)
    if p.runs:
        r = p.runs[0]
        r.bold = True
        r.font.size = Pt(12)
        r.font.name = "Times New Roman"

def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", (s or "")).strip().lower()

def _para_text(p) -> str:
    return p.text.strip()

def _find_para(doc, contains: str, start: int = 0) -> int:
    c = _norm(contains)
    for i in range(start, len(doc.paragraphs)):
        if c in _norm(_para_text(doc.paragraphs[i])):
            return i
    return -1

def _find_section_heading(doc, annexure_roman: str, start: int = 0) -> int:
    """Find the section heading like 'Annexure- I' avoiding list items with colons."""
    pattern = rf"^\s*annexure\s*-\s*{annexure_roman.strip().lower()}\b"
    for i in range(start, len(doc.paragraphs)):
        txt = doc.paragraphs[i].text.strip()
        if ":" not in txt and re.match(pattern, txt.lower()):
            return i
    return -1

def _set_para_text(p, text: str):
    """Replace paragraph text but keep first run's font."""
    if p.runs:
        f = p.runs[0].font
        fname = f.name or "Times New Roman"
        fsize = f.size or Pt(12)
        fbold = f.bold
        for r in list(p.runs):
            r._element.getparent().remove(r._element)
        run = p.add_run(text)
        run.font.name = fname
        run.font.size = fsize
        run.bold = fbold
    else:
        run = p.add_run(text)
        run.font.name = "Times New Roman"
        run.font.size = Pt(12)

def _delete_body_element(el):
    el.getparent().remove(el)

def _remove_paragraph(p):
    _delete_body_element(p._element)

def _add_centered_picture_after(paragraph_anchor, image_bytes: bytes, filename: str, caption: Optional[str] = None, temp_cleanup: Optional[List[Path]] = None):
    """Insert a new centered paragraph right BEFORE paragraph_anchor with the picture."""
    tmp = OUTPUT_DIR / f"tmp_{uuid.uuid4().hex}_{filename}"
    tmp.write_bytes(image_bytes)
    if temp_cleanup is not None:
        temp_cleanup.append(tmp)
    try:
        with Image.open(tmp) as im:
            w, h = im.size
        # scale to fit content width preserving aspect
        width_in = min(CONTENT_MAX_WIDTH_IN, w / 96.0) if w else CONTENT_MAX_WIDTH_IN
    except Exception:
        width_in = CONTENT_MAX_WIDTH_IN
    new_p = paragraph_anchor.insert_paragraph_before()
    new_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = new_p.add_run()
    run.add_picture(str(tmp), width=Inches(width_in))
    if caption:
        cap = paragraph_anchor.insert_paragraph_before()
        cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r2 = cap.add_run(caption)
        r2.font.size = Pt(9)
        r2.italic = True
    # NOTE: Temporary file is intentionally not unlinked here. It must remain on disk until doc.save().

def _clear_images_in_region(doc, start_section: str, end_section: Optional[str] = None):
    s_roman = re.sub(r"(?i)^annexure\s*-\s*", "", start_section).strip()
    hi = _find_section_heading(doc, s_roman)
    if hi < 0:
        hi = _find_para(doc, start_section)
    if hi < 0:
        return
    ni = -1
    if end_section and end_section != "__NO_NEXT__":
        e_roman = re.sub(r"(?i)^annexure\s*-\s*", "", end_section).strip()
        ni = _find_section_heading(doc, e_roman, hi + 1)
        if ni < 0:
            ni = _find_para(doc, end_section, hi + 1)
    end = ni if ni >= 0 else len(doc.paragraphs)
    for p in list(doc.paragraphs[hi + 1:end]):
        if p._element.xpath('.//w:drawing') or p._element.xpath('.//pic:pic'):
            _remove_paragraph(p)

def _find_table(doc, header_first_cell: str):
    c = _norm(header_first_cell)
    for t in doc.tables:
        if t.rows and c in _norm(t.rows[0].cells[0].text):
            return t
    return None

def _find_table_by_header(doc, must_contain: List[str]):
    """Match a table whose header row (first row) contains all given tokens (case-insensitive)."""
    for t in doc.tables:
        if t.rows:
            header_text = " ".join(c.text for c in t.rows[0].cells).upper()
            if all(token.upper() in header_text for token in must_contain):
                return t
    return None

def _find_table_after_heading(doc, heading_text: str, header_first_cell: str):
    """Find a table that appears AFTER a specific heading paragraph."""
    s_roman = heading_text.replace("Annexure-", "").strip()
    hi = _find_section_heading(doc, s_roman)
    if hi < 0:
        hi = _find_para(doc, heading_text)
    if hi < 0:
        return None
    body = doc.element.body
    heading_el = doc.paragraphs[hi]._p
    heading_idx = list(body).index(heading_el)

    target = _norm(header_first_cell)
    for tbl in doc.tables:
        tbl_idx = list(body).index(tbl._tbl)
        if tbl_idx > heading_idx:
            if tbl.rows and target in _norm(tbl.rows[0].cells[0].text):
                return tbl
    return None

def _clear_table_data_rows(table):
    """Remove all rows except the header (first row)."""
    for row in list(table.rows[1:]):
        row._tr.getparent().remove(row._tr)

def _format_table_cell(cell, text: str, bold=False, font_size=12, align=WD_ALIGN_PARAGRAPH.LEFT, border_color="CCCCCC"):
    cell.text = text
    tcPr = cell._tc.get_or_add_tcPr()

    # Remove existing tcBorders if any
    for existing_b in tcPr.findall(qn('w:tcBorders')):
        tcPr.remove(existing_b)

    tcBorders = OxmlElement('w:tcBorders')
    for border_name in ['top', 'left', 'bottom', 'right']:
        b = OxmlElement(f'w:{border_name}')
        b.set(qn('w:val'), 'single')
        b.set(qn('w:sz'), '4')
        b.set(qn('w:space'), '0')
        b.set(qn('w:color'), border_color)
        tcBorders.append(b)
    tcPr.append(tcBorders)

    # Vertical align center
    for existing_v in tcPr.findall(qn('w:vAlign')):
        tcPr.remove(existing_v)
    vAlign = OxmlElement('w:vAlign')
    vAlign.set(qn('w:val'), 'center')
    tcPr.append(vAlign)

    # Margins / padding
    for existing_m in tcPr.findall(qn('w:tcMar')):
        tcPr.remove(existing_m)
    tcMar = OxmlElement('w:tcMar')
    for m_name, val in [('top', '100'), ('bottom', '100'), ('left', '120'), ('right', '120')]:
        m = OxmlElement(f'w:{m_name}')
        m.set(qn('w:w'), val)
        m.set(qn('w:type'), 'dxa')
        tcMar.append(m)
    tcPr.append(tcMar)

    p = cell.paragraphs[0]
    p.alignment = align
    pf = p.paragraph_format
    pf.space_before = Pt(4)
    pf.space_after = Pt(4)
    pf.line_spacing = 1.15
    if p.runs:
        r = p.runs[0]
        r.bold = bold
        r.font.name = "Times New Roman"
        r.font.size = Pt(font_size)

def _fill_table_row(table, values: list, bold=False, font_size=12, border_color="CCCCCC", uppercase_col1=False):
    """Add a new row with the given values and formatted cells."""
    row = table.add_row()
    trPr = row._tr.get_or_add_trPr()
    trPr.append(OxmlElement('w:cantSplit'))

    for i, (cell, val) in enumerate(zip(row.cells, values)):
        text_val = str(val).strip()
        if uppercase_col1 and i == 1:
            text_val = text_val.upper()
        _format_table_cell(cell, text_val, bold=bold, font_size=font_size, align=WD_ALIGN_PARAGRAPH.LEFT, border_color=border_color)

def _is_header_row(vals: List[str]) -> bool:
    if not vals:
        return True
    v_norm = [_norm(str(v)) for v in vals if v is not None]
    if not v_norm:
        return True
    v_str = " ".join(v_norm)
    # Check if this row contains header-like keywords
    header_keywords = [
        "sl.no", "sl no", "s.no", "sno", "s. no", "s. no.", "serial no", "serial number",
        "participant name", "student name", "name of the participant", "name of the student",
        "register no", "register number", "reg no", "reg.no", "regno", "roll no", "roll number",
        "feedback", "feedback / rating", "comments", "remarks", "rating"
    ]
    for v in v_norm:
        if v in ("name", "participant name", "student name", "name of the participant", "name of the student"):
            return True
        if v in ("sl.no", "sl no", "s.no", "sno", "register no", "register number", "reg no", "reg.no", "feedback"):
            return True
    matches = sum(1 for kw in header_keywords if kw in v_str)
    return matches >= 2

def _clean_str(s) -> str:
    return re.sub(r'[^a-z0-9]', '', _norm(str(s or '')))

def _read_excel_or_csv(file_bytes: bytes, filename: str, kind: str = "participants"):
    import pandas as pd
    bio = io.BytesIO(file_bytes)
    if filename.lower().endswith(".csv"):
        return pd.read_csv(bio, dtype=str)
    excel_file = pd.ExcelFile(bio)
    sheet_names = excel_file.sheet_names
    target_sheet = sheet_names[0]
    if len(sheet_names) > 1:
        if kind == "feedback":
            for s in sheet_names:
                sl = s.lower()
                if any(k in sl for k in ["feedback", "response", "rating", "survey", "eval", "sheet2"]):
                    target_sheet = s
                    break
        elif kind == "participants":
            for s in sheet_names:
                sl = s.lower()
                if any(k in sl for k in ["participant", "student", "attendance", "list", "sheet1"]):
                    target_sheet = s
                    break
    return pd.read_excel(excel_file, sheet_name=target_sheet, dtype=str)

def _fix_df_headers(df):
    import pandas as pd
    def score_headers(cols):
        s = 0
        non_empty = 0
        for c in cols:
            cs = str(c or '').strip()
            sc = _clean_str(cs)
            if not sc or sc.startswith('unnamed') or sc in ('none', 'nan'):
                continue
            non_empty += 1
            keywords = ['participant', 'student', 'slno', 'sno', 'registerno', 'registernumber', 'regno', 'rollno', 'feedback', 'remark', 'comment', 'rating', 'response']
            if any(k in sc for k in keywords):
                s += 2
            elif 'name' in sc:
                s += 2
        # If only one cell in the entire row has content, it's a title/banner, not a column header row
        if non_empty <= 1 and len(cols) > 1:
            return 0
        return s

    best_score = score_headers(df.columns)
    best_idx = -1
    for i in range(min(5, len(df))):
        score = score_headers(df.iloc[i].values)
        if score > best_score:
            best_score = score
            best_idx = i

    if best_idx >= 0:
        df.columns = [str(v).strip() for v in df.iloc[best_idx]]
        df = df.iloc[best_idx+1:].reset_index(drop=True)

    df.columns = [re.sub(r'\s+', ' ', str(c)).strip() for c in df.columns]
    return df

def _parse_participants_tabular(file_bytes: bytes, filename: str) -> List[List[str]]:
    import pandas as pd
    df = _read_excel_or_csv(file_bytes, filename, kind="participants")
    df = _fix_df_headers(df)

    name_col = None
    for c in df.columns:
        nc = _clean_str(c)
        if nc in ('name', 'participantname', 'studentname', 'nameofparticipant'):
            name_col = c; break
    if not name_col:
        for c in df.columns:
            if 'name' in _clean_str(c):
                name_col = c; break

    reg_col = None
    for c in df.columns:
        if c == name_col: continue
        nc = _clean_str(c)
        if any(k in nc for k in ['registerno', 'registernumber', 'regno', 'rollno', 'reg.no', 'htno', 'id']):
            reg_col = c; break
    if not reg_col:
        for c in df.columns:
            if c != name_col and any(k in _clean_str(c) for k in ['reg', 'roll']):
                reg_col = c; break
    if not reg_col and len(df.columns) >= 2:
        reg_col = [c for c in df.columns if c != name_col][-1]

    if not name_col and len(df.columns) >= 2:
        name_col = df.columns[0]
        reg_col = df.columns[1]

    rows = []
    idx = 1
    for _, r in df.iterrows():
        n = '' if name_col is None or pd.isna(r.get(name_col)) else str(r.get(name_col)).strip()
        reg = '' if reg_col is None or pd.isna(r.get(reg_col)) else str(r.get(reg_col)).strip()
        if reg.endswith('.0') and reg[:-2].isdigit():
            reg = reg[:-2]
        if n or reg:
            if not _is_header_row([n, reg]):
                rows.append([str(idx), n, reg])
                idx += 1
    return rows

def _parse_feedback_tabular(file_bytes: bytes, filename: str) -> List[List[str]]:
    import pandas as pd
    df = _read_excel_or_csv(file_bytes, filename, kind="feedback")
    df = _fix_df_headers(df)

    name_col = None
    for c in df.columns:
        nc = _clean_str(c)
        if nc in ('name', 'participantname', 'studentname', 'nameofparticipant'):
            name_col = c; break
    if not name_col:
        for c in df.columns:
            if 'name' in _clean_str(c):
                name_col = c; break

    fb_col = None
    fb_keywords = ['feedback', 'remark', 'comment', 'rating', 'rate', 'suggestion', 'response', 'review', 'opinion', 'howwas', 'experience', 'content']
    for c in df.columns:
        if c == name_col: continue
        nc = _clean_str(c)
        if any(k in nc for k in fb_keywords):
            fb_col = c; break

    if not fb_col:
        non_id_cols = []
        for c in df.columns:
            if c == name_col: continue
            nc = _clean_str(c)
            if any(id_k in nc for id_k in ['slno', 'sno', 'serial', 'reg', 'roll', 'timestamp', 'date', 'time', 'email']):
                continue
            non_id_cols.append(c)
        if non_id_cols:
            fb_col = non_id_cols[0]

    if not fb_col and len(df.columns) == 2:
        fb_col = [c for c in df.columns if c != name_col][0]

    if not fb_col and len(df.columns) > 1:
        fb_col = [c for c in df.columns if c != name_col][-1]

    if not name_col and len(df.columns) >= 2:
        name_col = df.columns[0]
        fb_col = df.columns[1]

    rows = []
    idx = 1
    for _, r in df.iterrows():
        n = '' if name_col is None or pd.isna(r.get(name_col)) else str(r.get(name_col)).strip()
        fb = '' if fb_col is None or pd.isna(r.get(fb_col)) else str(r.get(fb_col)).strip()
        if n or fb:
            if not _is_header_row([n, fb]):
                rows.append([str(idx), n, fb])
                idx += 1
    return rows

def _parse_tabular(file_bytes: bytes, filename: str, columns: List[str]) -> List[List[str]]:
    """Legacy helper maintained for backward compatibility."""
    if any("feedback" in c.lower() for c in columns):
        return _parse_feedback_tabular(file_bytes, filename)
    else:
        return _parse_participants_tabular(file_bytes, filename)

def _calc_days(date_from: str, date_to: str) -> int:
    fmts = ["%d.%m.%Y", "%d/%m/%Y", "%Y-%m-%d"]
    a = b = None
    for f in fmts:
        try:
            a = datetime.strptime(date_from, f); break
        except Exception: pass
    for f in fmts:
        try:
            b = datetime.strptime(date_to, f); break
        except Exception: pass
    if not a or not b:
        return 1
    d = (b - a).days
    return max(1, d + 1)

# ---------- SDG AI ----------
def suggest_sdgs(title: str) -> List[int]:
    try:
        from backend.core.config import GEMINI_API_KEY
        from google import genai
        from google.genai import types
        if not GEMINI_API_KEY:
            return [4, 9]
        client = genai.Client(api_key=GEMINI_API_KEY)
        prompt = (f"Given this event title: '{title}'. Return ONLY a JSON array of 1-3 "
                  f"UN Sustainable Development Goal numbers (integers 1-17) most relevant. "
                  f"Example: [4,9,17]. No prose.")
        resp = client.models.generate_content(
            model="gemini-2.5-flash",
            contents=prompt,
            config=types.GenerateContentConfig(response_mime_type="application/json", temperature=0.0))
        import json
        txt = (resp.text or "").strip().replace("```json", "").replace("```", "")
        data = json.loads(txt)
        return [int(x) for x in data if 1 <= int(x) <= 17][:3]
    except Exception:
        return [4, 9]

def _sdg_logo_path(n: int) -> Optional[Path]:
    if not SDG_LOGO_DIR.exists():
        return None
    for f in SDG_LOGO_DIR.iterdir():
        m = re.search(r"(\d+)", f.stem)
        if m and int(m.group(1)) == n:
            return f
    return None

# ---------- main generator ----------
def generate_report(data: dict, files: dict) -> Path:
    print("[SENTINEL] event_report_editor.py v3 loaded from", __file__)
    """
    data: {title, dept, date_from, date_to, program_type, coordinator,
           speaker_name, speaker_desig, speaker_org, student_coord,
           sdgs:[ints], pos_text}
    files: {boucher:bytes, boucher_name, photos:[(bytes,name)],
            participants:(bytes,name), feedback:(bytes,name)}
    """
    rid = uuid.uuid4().hex
    out = OUTPUT_DIR / f"event_report_{rid}.docx"
    shutil.copy(SAMPLE_DOC, out)
    doc = Document(str(out))
    temp_files_to_cleanup: List[Path] = []

    title = data.get("title") or ""
    dept = data.get("dept") or ""
    date_from = data.get("date_from") or ""
    date_to = data.get("date_to") or ""
    days = _calc_days(date_from, date_to)
    date_label = f"{date_from} – {date_to}" if date_from and date_to else date_from or date_to
    ptype = data.get("program_type")
    ptype_full = ptype.strip() if (ptype and ptype.strip()) else "Seminar (Offline)"
    coord = data.get("coordinator") or ""
    speaker = data.get("speaker_name") or ""
    sdesig = data.get("speaker_desig") or ""
    sorg = data.get("speaker_org") or ""
    sdgs = data.get("sdgs") or []
    sdg_paragraph = data.get("sdg_paragraph") or ""
    pos_text = data.get("pos_text") or ""
    photo_items = data.get("photo_items") or []

    # Delete "Idea Lab Incharge" paragraph if present
    for p in list(doc.paragraphs):
        p_norm = _norm(_para_text(p)).replace("-", " ")
        if "idea lab incharge" in p_norm:
            _remove_paragraph(p)
    idea_lab_present = any("idea lab incharge" in _norm(_para_text(p)).replace("-", " ") for p in doc.paragraphs)
    print("Idea Lab Incharge present after deletion:", idea_lab_present)

    # In Annexure 1, change "Resource Person Details" into "Speaker Details"
    for p in doc.paragraphs:
        if "resource person details" in _norm(_para_text(p)):
            _set_para_text(p, "Speaker Details")

    # 1) top big heading title + Annexure VII heading title
    for p in doc.paragraphs:
        t = _para_text(p)
        if t and _norm(t) == _norm("Idea to Complete Electronics Product Development Lifecycle"):
            _set_para_text(p, title)

    # 2) rebuild the numbered list (items 1..12) with Department inserted, Video removed, renumbered
    # Remove video list item
    for p in list(doc.paragraphs):
        if "video & photos drive link" in p.text.lower():
            _remove_paragraph(p)

    # Remove wrapped leftover line of original title if present
    for i, p in enumerate(doc.paragraphs):
        if "title of the event" in p.text.lower():
            if i + 1 < len(doc.paragraphs) and "lifecycle" in doc.paragraphs[i + 1].text.lower() and ":" not in doc.paragraphs[i + 1].text:
                _remove_paragraph(doc.paragraphs[i + 1])
            break

    def rewrite_list():
        labels_order = [
            ("Title of the Event", title),
            ("Department", dept),
            ("Speaker Details", "Annexure- I"),
            ("Event Date", date_label),
            ("No of Days", f"{days} Days"),
            ("Event Coordinator", coord),
            ("Program Type", ptype_full),
            ("Boucher", "Annexure- II"),
            ("List of Participants", "Annexure- III"),
            ("Photographs", "Annexure- IV"),
            ("Participants Feedback", "Annexure- V"),
            ("SDG Covered & PO\u2019s", "Annexure- VII"),
        ]
        # 1) locate existing list paragraphs by CLEANED label (ignores any stray leading number)
        found = {}
        for p in doc.paragraphs:
            cleaned = _clean_leading_num(_para_text(p)).lower()
            for lbl, _ in labels_order:
                lbl_lower = lbl.lower()
                is_match = lbl_lower in cleaned or (lbl == "Speaker Details" and ("resource person" in cleaned or "speaker details" in cleaned))
                if is_match and lbl not in found:
                    found[lbl] = p
        # 2) if Department missing, CLONE the Title paragraph element (inherits exact style) & insert after it
        if "Department" not in found and "Title of the Event" in found:
            title_p = found["Title of the Event"]
            dept_el = deepcopy(title_p._p)
            title_p._p.addnext(dept_el)
            # re-scan to grab the new Department paragraph by element match
            for p in doc.paragraphs:
                if p._p == dept_el:
                    found["Department"] = p
                    break
        # 3) also DELETE the old "Video & Photos Drive Link" paragraph if still present
        for p in list(doc.paragraphs):
            if "video & photos drive link" in _clean_leading_num(_para_text(p)).lower():
                _remove_paragraph(p)
        # 4) renumber sequentially in DOCUMENT ORDER, uniform formatting with tab alignment
        ordered = [(lbl, val) for (lbl, val) in labels_order if lbl in found]
        all_p_elements = [p._p for p in doc.paragraphs]
        ordered.sort(key=lambda x: all_p_elements.index(found[x[0]]._p))
        for n, (lbl, val) in enumerate(ordered, start=1):
            _apply_aligned_list_format(found[lbl], n, lbl, val, tab_in=4.0)

    rewrite_list()

    # 3) Annexure I speaker table
    t1 = _find_table(doc, "NAME")
    if t1 and speaker:
        _clear_table_data_rows(t1)
        for cell in t1.rows[0].cells:
            _format_table_cell(cell, cell.text.strip(), bold=False, font_size=12, border_color="CCCCCC")
        _fill_table_row(t1, [speaker, sdesig, sorg], bold=False, font_size=12)

    # 4) Annexure II boucher image (center)
    if files.get("boucher"):
        _clear_images_in_region(doc, "Annexure- II", "Annexure- III")
        ni = _find_section_heading(doc, "III")
        anchor = doc.paragraphs[ni] if ni >= 0 else doc.paragraphs[-1]
        boucher_name = files.get("boucher_name", "boucher.png")
        temp_boucher = OUTPUT_DIR / f"tmp_boucher_{uuid.uuid4().hex}_{boucher_name}"
        temp_boucher.write_bytes(files["boucher"])
        temp_files_to_cleanup.append(temp_boucher)

        new_p = anchor.insert_paragraph_before()
        new_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = new_p.add_run()
        run.add_picture(str(temp_boucher), width=Inches(5.0))

    # 5) Annexure III participants table
    if files.get("participants"):
        rows = _parse_participants_tabular(files["participants"][0], files["participants"][1])
        t3 = _find_table_by_header(doc, ["NAME", "REGISTER"])
        if not t3:
            t3 = _find_table_after_heading(doc, "Annexure- III", "SL.No")
        if t3:
            _clear_table_data_rows(t3)
            # Format header row to match Screenshot 2: S.No. | Participant Name | Register Number
            headers = ["S.No.", "Participant Name", "Register Number"]
            for cell, h_text in zip(t3.rows[0].cells, headers):
                _format_table_cell(cell, h_text, bold=False, font_size=12, border_color="CCCCCC")
            inserted_count = 0
            for r in rows:
                if _is_header_row(r):
                    continue
                inserted_count += 1
                _fill_table_row(t3, [str(inserted_count), str(r[1]), str(r[2])], bold=False, font_size=12, uppercase_col1=True)
            print(f"[ANNEXURE III] inserted {inserted_count} rows")

    # 6) Annexure IV photographs (clear + add gallery)
    if photo_items or files.get("photos"):
        _clear_images_in_region(doc, "Annexure- IV", "Annexure- V")
        ni = _find_section_heading(doc, "V")
        anchor = doc.paragraphs[ni] if ni >= 0 else doc.paragraphs[-1]
        if photo_items:
            sorted_photos = sorted(photo_items, key=lambda x: x.get("order", 0))
            for photo_item in sorted_photos:
                file_id = photo_item.get("image_file_id") or photo_item.get("filename")
                resolved_path = None
                # Check PROCESSED_DIR first (where gallery uploads are saved)
                if file_id:
                    candidate = PROCESSED_DIR / file_id
                    if candidate.exists():
                        resolved_path = candidate
                    else:
                        # Fallback: search PROCESSED_DIR for a file ending with the filename
                        for f in PROCESSED_DIR.iterdir():
                            if f.name.endswith(file_id) or file_id.endswith(f.name):
                                resolved_path = f
                                break
                if resolved_path and resolved_path.exists():
                    # Embed the image
                    new_p = anchor.insert_paragraph_before()
                    new_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                    run = new_p.add_run()
                    run.add_picture(str(resolved_path), width=Inches(5.0))  # Explicit width
                    if photo_item.get("caption"):
                        cap = anchor.insert_paragraph_before()
                        cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
                        r2 = cap.add_run(photo_item["caption"])
                        r2.font.size = Pt(9)
                        r2.italic = True
                    spacer = anchor.insert_paragraph_before()
                    spacer.paragraph_format.space_after = Pt(12)
                    spacer.paragraph_format.space_before = Pt(12)
                else:
                    # Check base64 fallback from thumbnail if container was recycled
                    b64_str = photo_item.get("thumbnail", "")
                    if "base64," in b64_str:
                        try:
                            raw_b64 = b64_str.split("base64,")[1]
                            img_stream = io.BytesIO(base64.b64decode(raw_b64))
                            new_p = anchor.insert_paragraph_before()
                            new_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                            run = new_p.add_run()
                            run.add_picture(img_stream, width=Inches(5.0))
                            if photo_item.get("caption"):
                                cap = anchor.insert_paragraph_before()
                                cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
                                r2 = cap.add_run(photo_item["caption"])
                                r2.font.size = Pt(9)
                                r2.italic = True
                            spacer = anchor.insert_paragraph_before()
                            spacer.paragraph_format.space_after = Pt(12)
                            spacer.paragraph_format.space_before = Pt(12)
                        except Exception as b64_err:
                            print(f"WARNING: Could not resolve photo file on disk or base64: {file_id} - {b64_err}")
                    else:
                        print(f"WARNING: Could not resolve photo file on disk: {file_id}")
        elif files.get("photos"):
            for (b, name) in files["photos"]:
                tmp_p = OUTPUT_DIR / f"tmp_photo_{uuid.uuid4().hex}_{name}"
                tmp_p.write_bytes(b)
                temp_files_to_cleanup.append(tmp_p)
                new_p = anchor.insert_paragraph_before()
                new_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                run = new_p.add_run()
                run.add_picture(str(tmp_p), width=Inches(5.0))
                spacer = anchor.insert_paragraph_before()
                spacer.paragraph_format.space_after = Pt(12)
                spacer.paragraph_format.space_before = Pt(12)

    # 7) Annexure V feedback table
    if files.get("feedback"):
        rows = _parse_feedback_tabular(files["feedback"][0], files["feedback"][1])
        t5 = _find_table_by_header(doc, ["NAME", "Feedback"])
        if not t5:
            t5 = _find_table_after_heading(doc, "Annexure- V", "SL.No")
        if t5:
            _clear_table_data_rows(t5)
            # Format header row to match Screenshot 2: S.No. | Participant Name | Feedback
            headers = ["S.No.", "Participant Name", "Feedback"]
            for cell, h_text in zip(t5.rows[0].cells, headers):
                _format_table_cell(cell, h_text, bold=False, font_size=12, border_color="CCCCCC")
            inserted_count = 0
            for r in rows:
                if _is_header_row(r):
                    continue
                inserted_count += 1
                _fill_table_row(t5, [str(inserted_count), str(r[1]), str(r[2])], bold=False, font_size=12, uppercase_col1=True)
            print(f"[ANNEXURE V] inserted {inserted_count} rows")

    # 8) DELETE Annexure VI section (heading + subheading + table) up to Annexure VII
    vi_h = _find_section_heading(doc, "VI")
    vi7_h = _find_section_heading(doc, "VII")
    if vi_h >= 0 and vi7_h > vi_h:
        for p in list(doc.paragraphs[vi_h:vi7_h]):
            _remove_paragraph(p)
        for t in list(doc.tables):
            if t.rows and any("drive" in _norm(c.text) for row in t.rows for c in row.cells):
                _delete_body_element(t._tbl)

    # 9) Annexure VII SDG logos + POs
    _clear_images_in_region(doc, "Annexure- VII", "__NO_NEXT__")
    vi7_h = _find_section_heading(doc, "VII")
    sdg_h = _find_para(doc, "SDG Covered", vi7_h) if vi7_h >= 0 else -1
    anchor = None
    if sdg_h >= 0:
        for p in doc.paragraphs[sdg_h + 1:]:
            if _para_text(p):
                anchor = p
                break
    if anchor is None:
        anchor = doc.paragraphs[-1]

    if sdgs:
        # clear any old SDG images in Annexure VII region first
        _clear_images_in_region(doc, "Annexure- VII", "__NO_NEXT__")
        logo_p = anchor.insert_paragraph_before()
        logo_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        logo_p.paragraph_format.space_before = Pt(6)
        logo_p.paragraph_format.space_after = Pt(12)
        for n in sdgs:
            lp = _sdg_logo_path(n)
            if lp and lp.exists():
                run = logo_p.add_run()
                run.add_picture(str(lp), width=Inches(1.3))

    # Optional custom narrative paragraph for Annexure VII
    if sdg_paragraph.strip():
        vi7_h = _find_section_heading(doc, "VII")
        if vi7_h >= 0:
            narrative_paras = []
            for p in doc.paragraphs[vi7_h + 1:]:
                txt = _para_text(p)
                if "chief patron" in txt.lower():
                    break
                if (
                    "practical, industry-oriented" in txt.lower()
                    or "students will learn about" in txt.lower()
                    or "through demonstrations" in txt.lower()
                    or "bridge the gap between" in txt.lower()
                ):
                    narrative_paras.append(p)
            if narrative_paras:
                _set_para_text(narrative_paras[0], sdg_paragraph.strip())
                for extra_p in narrative_paras[1:]:
                    _remove_paragraph(extra_p)

    if pos_text.strip():
        cp_idx = _find_para(doc, "Chief Patron")
        cp_anchor = doc.paragraphs[cp_idx] if cp_idx >= 0 else None

        def _insert_or_add():
            if cp_anchor:
                return cp_anchor.insert_paragraph_before()
            return doc.add_paragraph()

        # 1. Heading: Program Outcomes (POs): in Times New Roman, 12pt, Bold
        po_head = _insert_or_add()
        _set_para_text(po_head, "Program Outcomes (POs):")
        if po_head.runs:
            po_head.runs[0].bold = True
            po_head.runs[0].font.size = Pt(12)
            po_head.runs[0].font.name = "Times New Roman"
        po_head.paragraph_format.space_before = Pt(12)
        po_head.paragraph_format.space_after = Pt(4)

        # 2. Introductory sentence (Screenshot 4)
        intro_sentence = "After successful completion of the program, the participants will be able to:"
        pos_lines = [l.strip() for l in pos_text.splitlines() if l.strip()]
        if not pos_lines or "after successful completion" not in pos_lines[0].lower():
            intro_p = _insert_or_add()
            _set_para_text(intro_p, intro_sentence)
            if intro_p.runs:
                intro_p.runs[0].bold = False
                intro_p.runs[0].font.size = Pt(12)
                intro_p.runs[0].font.name = "Times New Roman"
            intro_p.paragraph_format.space_before = Pt(0)
            intro_p.paragraph_format.space_after = Pt(4)
            intro_p.paragraph_format.line_spacing = 1.15

        # 3. Outcome items in Times New Roman 12pt
        for line in pos_lines:
            if "after successful completion" in line.lower():
                continue
            pp = _insert_or_add()
            _set_para_text(pp, line)
            if pp.runs:
                pp.runs[0].bold = False
                pp.runs[0].font.size = Pt(12)
                pp.runs[0].font.name = "Times New Roman"
            pp.paragraph_format.space_before = Pt(0)
            pp.paragraph_format.space_after = Pt(3)
            pp.paragraph_format.line_spacing = 1.15

        if cp_anchor:
            _insert_or_add()  # Blank spacing paragraph before Chief Patron

    # 10) Tail: replace "Programme Coordinators" with form-driven blocks (Screenshot 3 style)
    pc_idx = _find_para(doc, "Programme Coordinators")
    if pc_idx >= 0:
        for p in list(doc.paragraphs[pc_idx:]):
            _remove_paragraph(p)

    def _tail_heading(text, size=14):
        p = doc.add_paragraph()
        run = p.add_run(text)
        run.bold = True
        run.font.size = Pt(size)
        run.font.name = "Times New Roman"
        p.paragraph_format.space_before = Pt(12)
        p.paragraph_format.space_after = Pt(8)
        return p

    def _tail_detail(text, size=12, space_after=2):
        p = doc.add_paragraph()
        run = p.add_run(text)
        run.bold = True
        run.font.size = Pt(size)
        run.font.name = "Times New Roman"
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(space_after)
        p.paragraph_format.line_spacing = 1.15
        return p

    faculty_name = data.get("faculty_name") or ""
    faculty_dept = data.get("faculty_dept") or ""
    faculty_phone = data.get("faculty_phone") or ""
    student_list = data.get("student_coordinators") or []

    if faculty_name:
        _tail_heading("Faculty Coordinator", size=14)
        _tail_detail(faculty_name, size=12, space_after=2)
        if faculty_dept:
            _tail_detail(faculty_dept, size=12, space_after=2)
        if faculty_phone:
            _tail_detail(faculty_phone, size=12, space_after=14)

    if student_list:
        _tail_heading("Student Coordinators", size=14)
        for idx, s in enumerate(student_list):
            is_last = (idx == len(student_list) - 1)
            gap = 6 if is_last else 14
            if isinstance(s, dict):
                if s.get("name"):
                    _tail_detail(s["name"], size=12, space_after=2)
                if s.get("regno"):
                    _tail_detail(s["regno"], size=12, space_after=gap)
            elif isinstance(s, str) and s.strip():
                _tail_detail(s.strip(), size=12, space_after=gap)
    elif data.get("student_coord"):
        _tail_heading("Student Coordinators", size=14)
        _tail_detail(data["student_coord"], size=12, space_after=12)

    # Ensure "Areas to be Covered" is never present
    for p in list(doc.paragraphs):
        if "areas to be covered" in p.text.lower():
            _remove_paragraph(p)

    doc.save(str(out))

    # Clean up temporary files created within this specific generation run strictly AFTER doc.save()
    for tmp_f in temp_files_to_cleanup:
        try:
            tmp_f.unlink(missing_ok=True)
        except Exception:
            pass

    return out


def apply_preview_edits(
    report_id: str,
    text_replacements: List[dict] = None,
    deleted_texts: List[str] = None,
    image_replacements: List[dict] = None,
    deleted_images: List[int] = None,
) -> Path:
    """
    Applies live interactive edits made in the document preview directly to the .docx file:
    - Text replacements (e.g. college name, Chief Patron, Advisory Committee, coordinators, dates, table cells)
    - Paragraph and section deletions (removing specific blocks or sections)
    - Image replacements (replacing logo/image bytes in place preserving layout)
    - Image deletions (removing image drawings)
    """
    import base64
    from PIL import Image

    text_replacements = text_replacements or []
    deleted_texts = deleted_texts or []
    image_replacements = image_replacements or []
    deleted_images = deleted_images or []

    src_path = OUTPUT_DIR / report_id
    if not src_path.exists():
        raise FileNotFoundError(f"Report file {report_id} not found in output directory")

    doc = Document(str(src_path))

    def _norm(s: str) -> str:
        return ' '.join((s or '').split()).strip()

    # 1. Image modifications
    drawings = doc._element.xpath('.//w:drawing')

    # 1a. Replace images
    for item in image_replacements:
        try:
            idx = int(item.get("index", -1))
            b64_data = item.get("base64") or item.get("data") or ""
            if 0 <= idx < len(drawings) and b64_data:
                if "," in b64_data:
                    b64_data = b64_data.split(",", 1)[1]
                img_bytes = base64.b64decode(b64_data)
                blips = drawings[idx].xpath('.//a:blip')
                if blips:
                    r_id = blips[0].get(qn('r:embed'))
                    rel = doc.part.rels.get(r_id)
                    if rel and hasattr(rel, 'target_part'):
                        rel.target_part._blob = img_bytes
                        try:
                            im = Image.open(io.BytesIO(img_bytes))
                            fmt = (im.format or "PNG").upper()
                            mime_map = {
                                "JPEG": "image/jpeg",
                                "JPG": "image/jpeg",
                                "PNG": "image/png",
                                "GIF": "image/gif",
                                "WEBP": "image/webp",
                            }
                            rel.target_part._content_type = mime_map.get(fmt, f"image/{fmt.lower()}")
                        except Exception:
                            pass
        except Exception as e:
            print(f"[apply_preview_edits] Error replacing image: {e}")

    # 1b. Delete images (in reverse order so indices remain stable)
    valid_del_indices = sorted({int(i) for i in deleted_images if 0 <= int(i) < len(drawings)}, reverse=True)
    for del_idx in valid_del_indices:
        try:
            target_drawing = drawings[del_idx]
            parent = target_drawing.getparent()
            if parent is not None:
                parent.remove(target_drawing)
        except Exception as e:
            print(f"[apply_preview_edits] Error deleting image {del_idx}: {e}")

    # 2. Deleted texts / sections
    for raw_del in deleted_texts:
        del_t = _norm(raw_del)
        if not del_t:
            continue
        # Remove matching paragraphs in main document
        for p in list(doc.paragraphs):
            norm_p = _norm(p.text)
            if norm_p and (norm_p == del_t or (len(del_t) >= 8 and del_t in norm_p)):
                _remove_paragraph(p)
        # Clear or delete matching table cells / rows
        for t in doc.tables:
            for row in list(t.rows):
                row_texts = [_norm(c.text) for c in row.cells]
                if any(del_t == c_txt or (len(del_t) >= 8 and del_t in c_txt) for c_txt in row_texts):
                    for c in row.cells:
                        for p in list(c.paragraphs):
                            if del_t in _norm(p.text):
                                p.text = ""

    # 3. Text replacements
    for item in text_replacements:
        orig = (item.get("original") or "").strip()
        upd = (item.get("updated") or "").strip()
        if not orig or orig == upd:
            continue
        norm_orig = _norm(orig)

        def _apply_text_to_p(p):
            if orig in p.text:
                replaced_run = False
                for r in p.runs:
                    if orig in r.text:
                        r.text = r.text.replace(orig, upd)
                        replaced_run = True
                        break
                if not replaced_run:
                    if p.runs:
                        new_text = p.text.replace(orig, upd)
                        p.runs[0].text = new_text
                        for r in p.runs[1:]:
                            r.text = ""
                    else:
                        p.text = p.text.replace(orig, upd)
            elif norm_orig and norm_orig in _norm(p.text):
                if p.runs:
                    p.runs[0].text = upd
                    for r in p.runs[1:]:
                        r.text = ""
                else:
                    p.text = upd

        # In paragraphs
        for p in doc.paragraphs:
            _apply_text_to_p(p)

        # In tables
        for t in doc.tables:
            for row in t.rows:
                for cell in row.cells:
                    for p in cell.paragraphs:
                        _apply_text_to_p(p)

        # In section headers & footers
        for sec in doc.sections:
            for container in (sec.header, sec.footer):
                for p in container.paragraphs:
                    _apply_text_to_p(p)

    out_name = f"event_report_edited_{uuid.uuid4().hex[:8]}.docx"
    out_path = OUTPUT_DIR / out_name
    doc.save(str(out_path))
    return out_path
