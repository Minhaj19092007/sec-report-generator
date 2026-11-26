import io
import pytest
from pathlib import Path
from PIL import Image
import docx

from backend.services.analyzer import analyze_docx
from backend.services.modifier import modify_docx
from backend.models.schemas import ElementModification
from backend.core.config import PROCESSED_DIR

def _make_test_image(color=(120, 180, 240), size=(100, 100)) -> io.BytesIO:
    """Helper to generate a clean PNG in-memory image stream."""
    img = Image.new("RGB", size, color=color)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)
    return buf

# ----------------------------------------------------------------------------
# 1. FIXTURE 1: PARAGRAPH INDEX SHIFT REPORT
# ----------------------------------------------------------------------------
def test_synthetic_fixture_1_paragraph_index_shift(tmp_path: Path):
    """
    Test a document with 15 extra paragraphs before Event Details.
    The adaptive analyzer must find the fields dynamically by label matching,
    and modification must update the correct shifted paragraphs.
    """
    doc_path = tmp_path / "fixture_1_index_shift.docx"
    doc = docx.Document()

    # 15 filler paragraphs shifting indices
    for i in range(15):
        doc.add_paragraph(f"Introductory Foreword Paragraph {i+1}: Welcome to the annual symposium.")

    # Event Details fields starting at Paragraph 15
    doc.add_paragraph("Title of the Event : NextGen Embedded AI Workshop")
    doc.add_paragraph("Event Date : 18.11.2026")
    doc.add_paragraph("No of Days : 2 Days")
    doc.add_paragraph("Event Coordinator : Prof. Alan Turing")
    doc.add_paragraph("Program Type : Hands-on Workshop")

    doc.save(str(doc_path))

    # Analyze
    analysis = analyze_docx(doc_path, "fix_1_id", doc_path.name)
    elem_map = {e.id: e for e in analysis.elements}

    # Verify detection
    assert "event_title" in elem_map
    assert "event_date" in elem_map
    assert "num_days" in elem_map
    assert "event_coordinator" in elem_map
    assert "program_type" in elem_map

    assert elem_map["event_title"].current_value == "NextGen Embedded AI Workshop"
    assert elem_map["event_date"].current_value == "18.11.2026"
    assert elem_map["event_coordinator"].current_value == "Prof. Alan Turing"
    assert elem_map["event_title"].confidence == "high"

    # Verify element_ref points to shifted paragraph 15, not 17!
    assert elem_map["event_title"].element_ref["indices"] == [15]
    assert elem_map["event_date"].element_ref["indices"] == [16]

    # Test modification
    mods = [
        ElementModification(
            element_id="event_title",
            replacement_type="text",
            text_value="Quantum Machine Learning Workshop"
        ),
        ElementModification(
            element_id="event_date",
            replacement_type="date",
            date_value="25.11.2026"
        )
    ]
    res = modify_docx(doc_path, mods, "modified_shift.docx")
    assert res.changes_count == 2
    assert res.validation.is_valid is True

    out_file = PROCESSED_DIR / res.modified_filename
    modified_doc = docx.Document(str(out_file))

    # Verify correct paragraphs updated
    assert "Quantum Machine Learning Workshop" in modified_doc.paragraphs[15].text
    assert "25.11.2026" in modified_doc.paragraphs[16].text

    # Verify forewords untouched
    assert "Introductory Foreword Paragraph 1" in modified_doc.paragraphs[0].text
    assert "Introductory Foreword Paragraph 15" in modified_doc.paragraphs[14].text

# ----------------------------------------------------------------------------
# 2. FIXTURE 2: EVENT DETAILS INSIDE TWO-COLUMN TABLE
# ----------------------------------------------------------------------------
def test_synthetic_fixture_2_table_based_event_details(tmp_path: Path):
    """
    Test a document where Event Details are organized in a 2-column key-value table.
    The adaptive analyzer must detect the fields, assign table_cell element_ref,
    and modification must update the target table cells without breaking the table.
    """
    doc_path = tmp_path / "fixture_2_table_details.docx"
    doc = docx.Document()

    doc.add_paragraph("ANNUAL EVENT REPORT 2026")

    # Key-Value Table
    t = doc.add_table(rows=6, cols=2)
    t_data = [
        ("Title of the Event", "Cloud Microservices Masterclass"),
        ("Event Date", "14.10.2026"),
        ("Event Coordinator", "Dr. Grace Hopper"),
        ("No of Days", "3 Days"),
        ("Program Type", "Technical Seminar"),
        ("Resource Person", "Dr. John von Neumann"),
    ]
    for r_idx, (label, val) in enumerate(t_data):
        t.rows[r_idx].cells[0].text = label
        t.rows[r_idx].cells[1].text = val

    doc.save(str(doc_path))

    # Analyze
    analysis = analyze_docx(doc_path, "fix_2_id", doc_path.name)
    elem_map = {e.id: e for e in analysis.elements}

    assert "event_title" in elem_map
    assert "event_date" in elem_map
    assert "event_coordinator" in elem_map
    assert "num_days" in elem_map
    assert "program_type" in elem_map
    assert "resource_person_ref" in elem_map

    assert elem_map["event_title"].current_value == "Cloud Microservices Masterclass"
    assert elem_map["event_coordinator"].current_value == "Dr. Grace Hopper"

    # Verify table_cell reference
    coord_ref = elem_map["event_coordinator"].element_ref
    assert coord_ref["type"] == "table_cell"
    assert coord_ref["table_index"] == 0
    assert coord_ref["row"] == 2
    assert coord_ref["col"] == 1

    # Test modification
    mods = [
        ElementModification(
            element_id="event_coordinator",
            replacement_type="text",
            text_value="Dr. Barbara Liskov"
        ),
        ElementModification(
            element_id="event_date",
            replacement_type="date",
            date_value="20.10.2026"
        )
    ]
    res = modify_docx(doc_path, mods, "modified_table_details.docx")
    assert res.changes_count == 2
    assert res.validation.is_valid is True

    out_file = PROCESSED_DIR / res.modified_filename
    modified_doc = docx.Document(str(out_file))

    mod_t = modified_doc.tables[0]
    assert mod_t.rows[2].cells[1].text.strip() == "Dr. Barbara Liskov"
    assert mod_t.rows[1].cells[1].text.strip() == "20.10.2026"
    assert mod_t.rows[0].cells[1].text.strip() == "Cloud Microservices Masterclass"

# ----------------------------------------------------------------------------
# 3. FIXTURE 3: MISSING FIELDS AND ADDITIONAL CUSTOM FIELDS
# ----------------------------------------------------------------------------
def test_synthetic_fixture_3_missing_and_custom_fields(tmp_path: Path):
    """
    Test a document with only 3 standard fields and 2 custom fields.
    The adaptive analyzer must NOT inject sample fallbacks for missing fields,
    and must detect custom fields under EVENT_DETAILS.
    """
    doc_path = tmp_path / "fixture_3_missing_custom.docx"
    doc = docx.Document()

    doc.add_paragraph("Title of the Event : Cybersecurity & Ethical Hacking Symposium")
    doc.add_paragraph("Event Date : 05.12.2026")
    doc.add_paragraph("Event Coordinator : Prof. Claude Shannon")
    doc.add_paragraph("Venue : Ramanujan Grand Auditorium")
    doc.add_paragraph("Total Budget : INR 1,50,000")

    doc.save(str(doc_path))

    analysis = analyze_docx(doc_path, "fix_3_id", doc_path.name)
    elem_map = {e.id: e for e in analysis.elements}

    # Verify present fields
    assert "event_title" in elem_map
    assert "event_date" in elem_map
    assert "event_coordinator" in elem_map

    # Verify custom fields detected
    assert "custom_field_venue" in elem_map
    assert elem_map["custom_field_venue"].current_value == "Ramanujan Grand Auditorium"
    assert "custom_field_total_budget" in elem_map
    assert elem_map["custom_field_total_budget"].current_value == "INR 1,50,000"

    # CRITICAL: Verify NO sample fallbacks injected!
    assert "num_days" not in elem_map, "num_days was not in document and must not be fabricated"
    assert "annexure_vi_drive_link" not in elem_map, "drive link was not in document and must not be fabricated"
    for elem in analysis.elements:
        assert elem.current_value != "29.08.2026"
        assert elem.current_value != "1 Days"
        assert elem.current_value != "Dr.M.Yuvaraj"

    # Test modifying custom field
    mods = [
        ElementModification(
            element_id="custom_field_venue",
            replacement_type="text",
            text_value="Aryabhata Convention Hall"
        )
    ]
    res = modify_docx(doc_path, mods, "modified_custom.docx")
    assert res.changes_count == 1

    out_file = PROCESSED_DIR / res.modified_filename
    modified_doc = docx.Document(str(out_file))
    assert "Aryabhata Convention Hall" in modified_doc.paragraphs[3].text

# ----------------------------------------------------------------------------
# 4. FIXTURE 4: FOUR PHOTOGRAPHS ENUMERATION & REPLACEMENT
# ----------------------------------------------------------------------------
def test_synthetic_fixture_4_four_photographs(tmp_path: Path):
    """
    Test a document with 4 event photographs.
    The adaptive analyzer must enumerate all 4 photos (photo 1 to 4)
    without capping at 2. Modification of photo 3 must replace its bytes.
    """
    doc_path = tmp_path / "fixture_4_photos.docx"
    doc = docx.Document()

    doc.add_paragraph("Title of the Event : Robotics Exhibition")
    doc.add_paragraph("ANNEXURE- IV : Event Photographs")

    # Add 4 distinct images
    for i in range(4):
        p = doc.add_paragraph(f"Photo {i+1} Caption")
        img_buf = _make_test_image(color=(50 * (i+1), 40 * (i+1), 30 * (i+1)))
        doc.add_picture(img_buf, width=docx.shared.Inches(2.5))

    doc.save(str(doc_path))

    analysis = analyze_docx(doc_path, "fix_4_id", doc_path.name)
    elem_map = {e.id: e for e in analysis.elements}

    # Verify all 4 photos detected
    assert "annexure_iv_photo_1" in elem_map
    assert "annexure_iv_photo_2" in elem_map
    assert "annexure_iv_photo_3" in elem_map
    assert "annexure_iv_photo_4" in elem_map

    # Test modifying photo 3
    new_img = Image.new("RGB", (300, 300), color=(255, 0, 128))
    new_buf = io.BytesIO()
    new_img.save(new_buf, format="PNG")
    import base64
    new_b64 = "data:image/png;base64," + base64.b64encode(new_buf.getvalue()).decode("utf-8")

    mods = [
        ElementModification(
            element_id="annexure_iv_photo_3",
            replacement_type="image",
            image_base64=new_b64,
            image_mode="preserve_aspect"
        )
    ]
    res = modify_docx(doc_path, mods, "modified_photo_3.docx")
    assert res.changes_count == 1
    assert res.validation.is_valid is True

    out_file = PROCESSED_DIR / res.modified_filename
    modified_doc = docx.Document(str(out_file))

    # Verify photo 3 rel bytes in modified document
    target_r_id = elem_map["annexure_iv_photo_3"].element_ref["rId"]
    assert target_r_id in modified_doc.part.rels
    blob = modified_doc.part.rels[target_r_id].target_part.blob
    assert len(blob) == len(new_buf.getvalue())

# ----------------------------------------------------------------------------
# 5. FIXTURE 5: TABLES IN DIFFERENT ORDER
# ----------------------------------------------------------------------------
def test_synthetic_fixture_5_tables_different_order(tmp_path: Path):
    """
    Test a document where tables appear in reverse/arbitrary order:
    Table 0: Feedback Table
    Table 1: Drive Link Table
    Table 2: Participants List
    Table 3: Resource Person Table
    The adaptive analyzer must match tables by content/headers rather than index.
    """
    doc_path = tmp_path / "fixture_5_diff_order.docx"
    doc = docx.Document()

    doc.add_paragraph("Event Report 2026")

    # Table 0: Feedback Table
    t0 = doc.add_table(rows=3, cols=3)
    t0_data = [
        ["SL.No.", "Student Name", "Feedback Comments"],
        ["1", "Alice", "Superb seminar"],
        ["2", "Bob", "Very informative"],
    ]
    for r_i, row in enumerate(t0_data):
        for c_i, val in enumerate(row):
            t0.rows[r_i].cells[c_i].text = val

    # Table 1: Drive Link Table
    t1 = doc.add_table(rows=2, cols=2)
    t1.rows[0].cells[0].text = "Media"
    t1.rows[0].cells[1].text = "URL"
    t1.rows[1].cells[0].text = "Drive Folder"
    t1.rows[1].cells[1].text = "https://drive.google.com/drive/folders/DIFF_ORDER_TEST_FOLDER"

    # Table 2: Participants List Table
    t2 = doc.add_table(rows=3, cols=4)
    t2_data = [
        ["SL.No.", "NAME", "REGISTER NO", "DEPARTMENT"],
        ["1", "Charlie", "REG1001", "ECE"],
        ["2", "David", "REG1002", "CSE"],
    ]
    for r_i, row in enumerate(t2_data):
        for c_i, val in enumerate(row):
            t2.rows[r_i].cells[c_i].text = val

    # Table 3: Resource Person Table
    t3 = doc.add_table(rows=2, cols=3)
    t3.rows[0].cells[0].text = "RESOURCE PERSON"
    t3.rows[0].cells[1].text = "DESIGNATION"
    t3.rows[0].cells[2].text = "TOPIC"
    t3.rows[1].cells[0].text = "Dr. Linus Torvalds"
    t3.rows[1].cells[1].text = "Principal Architect"
    t3.rows[1].cells[2].text = "Kernel Development"

    doc.save(str(doc_path))

    analysis = analyze_docx(doc_path, "fix_5_id", doc_path.name)
    elem_map = {e.id: e for e in analysis.elements}

    # Verify tables mapped to correct indices
    assert "annexure_v_feedback" in elem_map
    assert elem_map["annexure_v_feedback"].element_ref["index"] == 0

    assert "annexure_vi_drive_link" in elem_map
    assert elem_map["annexure_vi_drive_link"].element_ref["table_index"] == 1
    assert "DIFF_ORDER_TEST_FOLDER" in elem_map["annexure_vi_drive_link"].current_value

    assert "annexure_iii_participants" in elem_map
    assert elem_map["annexure_iii_participants"].element_ref["index"] == 2

    assert "annexure_i_resource_person" in elem_map
    assert elem_map["annexure_i_resource_person"].element_ref["index"] == 3

    # Test modifying participants in Table 2
    new_parts = [
        ["SL.No.", "NAME", "REGISTER NO", "DEPARTMENT"],
        ["1", "ZACK SNYDER", "REG9999", "MEDIA"],
    ]
    mods = [
        ElementModification(
            element_id="annexure_iii_participants",
            replacement_type="table",
            table_value=new_parts
        )
    ]
    res = modify_docx(doc_path, mods, "modified_table_order.docx")
    assert res.changes_count == 1

    out_file = PROCESSED_DIR / res.modified_filename
    modified_doc = docx.Document(str(out_file))

    # Verify Table 2 (Participants) was updated
    assert len(modified_doc.tables[2].rows) == 2
    assert modified_doc.tables[2].rows[1].cells[1].text.strip() == "ZACK SNYDER"

    # Verify Table 0 (Feedback) and Table 1 (Drive) were not corrupted
    assert modified_doc.tables[0].rows[1].cells[1].text.strip() == "Alice"
    assert "DIFF_ORDER_TEST_FOLDER" in modified_doc.tables[1].rows[1].cells[1].text
