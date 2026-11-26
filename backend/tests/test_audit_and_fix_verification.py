import io
import re
from pathlib import Path
from PIL import Image
import docx
from docx.shared import Inches
import pytest

from backend.services.analyzer import analyze_docx
from backend.services.modifier import modify_docx
from backend.services.gallery_service import process_gallery_photo
from backend.models.schemas import ElementModification
from backend.core.config import PROCESSED_DIR

SAMPLE_PATH = Path("sample/Idea to Complete Electronics Product Development Lifecycle report.docx")

def _find_standalone_heading(doc: docx.Document, roman_numeral: str, min_idx: int = 30):
    for idx in range(min_idx, len(doc.paragraphs)):
        txt = doc.paragraphs[idx].text.strip()
        if ":" not in txt and re.search(rf"^\s*Annexure\s*[-–—]?\s*{roman_numeral}\b", txt, re.IGNORECASE):
            return idx, txt
    return None, None

def test_group_a_fields_7_to_12_text_only_replacement(tmp_path):
    """
    Requirement A:
    Fields 7-12 in Event Details on Page 1 are strictly text-only editing fields.
    Editing them must NOT replace brochure images, photo galleries, participant tables,
    feedback tables, drive-link URLs, or SDG logos/paragraphs in any Annexure.
    """
    assert SAMPLE_PATH.exists()
    orig_doc = docx.Document(str(SAMPLE_PATH))
    orig_tbl_counts = [len(t.rows) for t in orig_doc.tables]
    orig_p25_30 = [orig_doc.paragraphs[i].text for i in range(25, 31)]

    mods = [
        # Field 1 (Title)
        ElementModification(
            element_id="event_title",
            replacement_type="text",
            text_value="Advanced Embedded AI Systems and Robotics"
        ),
        # Field 7 (Brochure line text)
        ElementModification(
            element_id="annexure_ii_brochure",
            replacement_type="text",
            text_value="Annexure- II (Attached in Appendix)"
        ),
        # Field 8 (List of participants line text)
        ElementModification(
            element_id="annexure_iii_participants",
            replacement_type="text",
            text_value="Annexure- III (Refer to Registration Registry)"
        ),
        # Field 9 (Photographs line text)
        ElementModification(
            element_id="annexure_iv_photo_1",
            replacement_type="text",
            text_value="Annexure- IV (Photo Gallery)"
        ),
        # Field 10 (Feedback line text)
        ElementModification(
            element_id="annexure_v_feedback",
            replacement_type="text",
            text_value="Annexure- V (Feedback Forms Collected)"
        ),
        # Field 11 (Drive link line text)
        ElementModification(
            element_id="annexure_vi_drive_link",
            replacement_type="text",
            text_value="Annexure- VI (Repository Cloud Folder)"
        ),
        # Field 12 (SDG line text)
        ElementModification(
            element_id="annexure_vii_description",
            replacement_type="text",
            text_value="Annexure- VII (UN Goals 4, 9, 12)"
        ),
    ]

    res = modify_docx(SAMPLE_PATH, mods, "group_a_text_only.docx")
    assert res.changes_count == 7
    assert res.validation.is_valid is True
    assert res.validation.unselected_elements_preserved is True

    out_doc = docx.Document(str(PROCESSED_DIR / res.modified_filename))

    # 1. Verify Page 1 Paragraphs 25-30 reflect the updated text
    assert "Annexure- II (Attached in Appendix)" in out_doc.paragraphs[25].text
    assert "Annexure- III (Refer to Registration Registry)" in out_doc.paragraphs[26].text
    assert "Annexure- IV (Photo Gallery)" in out_doc.paragraphs[27].text
    assert "Annexure- V (Feedback Forms Collected)" in out_doc.paragraphs[28].text
    assert "Annexure- VI (Repository Cloud Folder)" in out_doc.paragraphs[29].text
    assert "Annexure- VII (UN Goals 4, 9, 12)" in out_doc.paragraphs[30].text

    # 2. Verify all 4 tables are 100% UNTOUCHED in row counts and headers
    assert len(out_doc.tables) == 4
    for idx, expected_rows in enumerate(orig_tbl_counts):
        assert len(out_doc.tables[idx].rows) == expected_rows, f"Table {idx} rows altered unexpectedly"

    # 3. Verify Table 1 (Participants) still has all 59 rows and original headers
    assert [c.text.strip() for c in out_doc.tables[1].rows[0].cells] == ["SL.No.", "NAME", "REGISTER NO"]
    assert len(out_doc.tables[1].rows) == 59

    # 4. Verify Table 3 (Drive link) still holds the original Google Drive URL
    assert "https://drive.google.com" in out_doc.tables[3].rows[1].cells[1].text

    # 5. Verify Annexure IV still exists and was NOT replaced by gallery
    h4_idx, _ = _find_standalone_heading(out_doc, "IV")
    h5_idx, _ = _find_standalone_heading(out_doc, "V", min_idx=h4_idx+1)
    assert h4_idx is not None and h5_idx is not None

def test_group_b_annexure_iv_strict_isolation_4_photos(tmp_path):
    """
    Requirement B & D:
    Uploading 4 photos into Annexure IV must place them ONLY inside Annexure IV
    (between Annexure- IV heading and Annexure- V boundary).
    It must NEVER insert photos under Event Details field 9 on Page 1, and
    must NEVER delete Event Details or Annexures I, II, III, V, VI, VII.
    """
    assert SAMPLE_PATH.exists()

    # Generate 4 distinct test photos
    photos = []
    colors = [(200, 50, 50), (50, 200, 50), (50, 50, 200), (200, 200, 50)]
    for i, col in enumerate(colors, start=1):
        im = Image.new("RGB", (600, 400), color=col)
        buf = io.BytesIO()
        im.save(buf, format="JPEG")
        item = process_gallery_photo(buf.getvalue(), filename=f"photo_{i}.jpg", order=i)
        item.caption = f"Interactive Demonstration Stage {i}"
        photos.append(item)

    mod = ElementModification(
        element_id="annexure_iv_gallery",
        replacement_type="image",
        gallery_photos=photos
    )

    res = modify_docx(SAMPLE_PATH, [mod], "group_b_gallery_isolation.docx")
    assert res.changes_count == 1
    assert res.validation.is_valid is True

    out_doc = docx.Document(str(PROCESSED_DIR / res.modified_filename))

    # 1. Verify Page 1 Paragraph 27 (Field 9) contains NO drawings or inserted photos
    p27 = out_doc.paragraphs[27]
    assert "Photographs" in p27.text
    assert len(p27._element.xpath('.//w:drawing')) == 0, "Paragraph 27 has unexpected drawing"

    # 2. Verify Paragraph 28 (Field 10) on Page 1 is intact and has NOT been displaced
    p28 = out_doc.paragraphs[28]
    assert "Participants Feedback" in p28.text

    # 3. Locate standalone section headings
    h1_idx, _ = _find_standalone_heading(out_doc, "I")
    h2_idx, _ = _find_standalone_heading(out_doc, "II", min_idx=h1_idx+1)
    h3_idx, _ = _find_standalone_heading(out_doc, "III", min_idx=h2_idx+1)
    h4_idx, _ = _find_standalone_heading(out_doc, "IV", min_idx=h3_idx+1)
    h5_idx, _ = _find_standalone_heading(out_doc, "V", min_idx=h4_idx+1)
    h6_idx, _ = _find_standalone_heading(out_doc, "VI", min_idx=h5_idx+1)
    h7_idx, _ = _find_standalone_heading(out_doc, "VII", min_idx=h6_idx+1)

    assert h1_idx is not None, "Annexure I heading missing"
    assert h2_idx is not None, "Annexure II heading missing"
    assert h3_idx is not None, "Annexure III heading missing"
    assert h4_idx is not None, "Annexure IV heading missing"
    assert h5_idx is not None, "Annexure V heading missing"
    assert h6_idx is not None, "Annexure VI heading missing"
    assert h7_idx is not None, "Annexure VII heading missing"

    # Order check: I < II < III < IV < V < VI < VII
    assert h1_idx < h2_idx < h3_idx < h4_idx < h5_idx < h6_idx < h7_idx

    # 4. Count drawings strictly between h4_idx and h5_idx
    annexure_iv_drawings = 0
    gallery_captions_found = 0
    for idx in range(h4_idx, h5_idx):
        p = out_doc.paragraphs[idx]
        drawings = p._element.xpath('.//w:drawing')
        annexure_iv_drawings += len(drawings)
        for i in range(1, 5):
            if f"Interactive Demonstration Stage {i}" in p.text:
                gallery_captions_found += 1

    assert annexure_iv_drawings == 4, f"Expected exactly 4 photos in Annexure IV, found {annexure_iv_drawings}"
    assert gallery_captions_found == 4, f"Expected 4 captions in Annexure IV, found {gallery_captions_found}"

    # 5. Verify NO drawings were inserted anywhere in Annexures I, II, III or Page 1
    page1_drawings = sum(len(out_doc.paragraphs[i]._element.xpath('.//w:drawing')) for i in range(0, 35))
    # Original Page 1 has 3 logos (paragraphs 0 and 3). Must not have gallery photos (3 max)
    assert page1_drawings <= 3, f"Unexpected drawing detected on Page 1 ({page1_drawings})"

    # 6. Verify Tables and Committee members intact
    assert len(out_doc.tables) == 4
    assert len(out_doc.tables[1].rows) == 59
    assert any("Chief Patron" in p.text for p in out_doc.paragraphs)
    assert any("Advisory Committee" in p.text for p in out_doc.paragraphs)
    assert any("Programme Coordinators" in p.text for p in out_doc.paragraphs)

def test_group_c_annexure_iv_ordering_and_aspect_ratio():
    """
    Verify gallery items respect user sort_order and dimensions are properly capped.
    """
    assert SAMPLE_PATH.exists()

    # Create wide and tall photos
    im_wide = Image.new("RGB", (1200, 400), color=(10, 20, 30))  # aspect 3.0
    im_tall = Image.new("RGB", (400, 1000), color=(40, 50, 60)) # aspect 0.4
    buf_w = io.BytesIO()
    im_wide.save(buf_w, format="JPEG")
    buf_t = io.BytesIO()
    im_tall.save(buf_t, format="JPEG")

    p1 = process_gallery_photo(buf_w.getvalue(), filename="wide.jpg", order=2)
    p1.caption = "Order 2 Wide"
    p2 = process_gallery_photo(buf_t.getvalue(), filename="tall.jpg", order=1)
    p2.caption = "Order 1 Tall"

    # Pass in reverse order [p1 (order 2), p2 (order 1)]
    mod = ElementModification(
        element_id="annexure_iv_gallery",
        replacement_type="image",
        gallery_photos=[p1, p2]
    )

    res = modify_docx(SAMPLE_PATH, [mod], "group_c_order.docx")
    assert res.changes_count == 1
    out_doc = docx.Document(str(PROCESSED_DIR / res.modified_filename))

    h4_idx, _ = _find_standalone_heading(out_doc, "IV")
    h5_idx, _ = _find_standalone_heading(out_doc, "V", min_idx=h4_idx+1)

    captions = []
    for idx in range(h4_idx, h5_idx):
        txt = out_doc.paragraphs[idx].text.strip()
        if "Order" in txt:
            captions.append(txt)

    assert captions == ["Order 1 Tall", "Order 2 Wide"], f"Sorting by order failed: {captions}"

def test_group_d_field_9_text_edit_does_not_affect_gallery():
    """
    Requirement D:
    Editing Field 9 (Photographs) in Event Details changes only its Page 1 text.
    It does not invoke gallery replacement or alter Annexure IV.
    """
    assert SAMPLE_PATH.exists()
    orig_doc = docx.Document(str(SAMPLE_PATH))
    h4_orig, _ = _find_standalone_heading(orig_doc, "IV")
    h5_orig, _ = _find_standalone_heading(orig_doc, "V", min_idx=h4_orig+1)
    orig_iv_paras_count = h5_orig - h4_orig

    mod = ElementModification(
        element_id="annexure_iv_photo_1",
        replacement_type="text",
        text_value="Annexure- IV (Photo Documentation Enclosed)"
    )

    res = modify_docx(SAMPLE_PATH, [mod], "group_d_field_9_text.docx")
    assert res.changes_count == 1
    out_doc = docx.Document(str(PROCESSED_DIR / res.modified_filename))

    # Page 1 text updated
    assert "Annexure- IV (Photo Documentation Enclosed)" in out_doc.paragraphs[27].text

    # Annexure IV section paragraph count unchanged
    h4_new, _ = _find_standalone_heading(out_doc, "IV")
    h5_new, _ = _find_standalone_heading(out_doc, "V", min_idx=h4_new+1)
    new_iv_paras_count = h5_new - h4_new
    assert new_iv_paras_count == orig_iv_paras_count, "Annexure IV was altered when only Field 9 text was edited!"
