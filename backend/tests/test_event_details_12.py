import io
from pathlib import Path
from PIL import Image
import docx
import pytest

from backend.services.analyzer import analyze_docx
from backend.services.modifier import modify_docx
from backend.models.schemas import ElementModification

SAMPLE_PATH = Path("sample/Idea to Complete Electronics Product Development Lifecycle report.docx")

def test_12_event_details_fields_detected_and_categorized():
    """Verify all 12 requested fields are present, properly categorized under EVENT_DETAILS, and labeled."""
    assert SAMPLE_PATH.exists()
    analysis = analyze_docx(SAMPLE_PATH, "doc_test_12", SAMPLE_PATH.name)
    
    event_fields = [e for e in analysis.elements if e.category == "EVENT_DETAILS"]
    assert len(event_fields) >= 12, f"Expected at least 12 fields in EVENT_DETAILS, got {len(event_fields)}"
    
    field_ids = [e.id for e in event_fields]
    expected_ids = [
        "event_title",
        "resource_person_ref",
        "event_date",
        "num_days",
        "event_coordinator",
        "program_type",
        "annexure_ii_brochure",
        "annexure_iii_participants",
        "annexure_iv_photo_1",
        "annexure_v_feedback",
        "annexure_vi_drive_link",
        "annexure_vii_description",
    ]
    for expected_id in expected_ids:
        assert expected_id in field_ids, f"Field '{expected_id}' not found in EVENT_DETAILS"
        
    elem_by_id = {e.id: e for e in event_fields}
    assert "1. Title of the Event" in elem_by_id["event_title"].label
    assert "2. Resource Person" in elem_by_id["resource_person_ref"].label
    assert "3. Event Date" in elem_by_id["event_date"].label
    assert "4. No of Days" in elem_by_id["num_days"].label
    assert "5. Event Coordinator" in elem_by_id["event_coordinator"].label
    assert "6. Program Type" in elem_by_id["program_type"].label
    assert "7. Boucher / Brochure" in elem_by_id["annexure_ii_brochure"].label
    assert "8. List of Participants" in elem_by_id["annexure_iii_participants"].label
    assert "9. Photographs" in elem_by_id["annexure_iv_photo_1"].label
    assert "10. Participants Feedback" in elem_by_id["annexure_v_feedback"].label
    assert "11. Video & Photos Drive Link" in elem_by_id["annexure_vi_drive_link"].label
    assert "12. SDG Covered & PO's" in elem_by_id["annexure_vii_description"].label

def test_modify_all_12_event_details_fields_simultaneously():
    """Test modifying all 12 Event Details fields in a single batch and verify correct document updates."""
    # Create replacement image
    img = Image.new("RGBA", (400, 250), color=(50, 150, 200, 255))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    img_b64 = "data:image/png;base64," + buf.getvalue().hex()  # will decode or we can pass raw base64
    import base64
    img_b64 = "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("utf-8")

    modifications = [
        # 1. Title of the Event
        ElementModification(
            element_id="event_title",
            replacement_type="text",
            text_value="AI & Embedded Robotics Product Engineering Workshop"
        ),
        # 2. Resource Person
        ElementModification(
            element_id="resource_person_ref",
            replacement_type="text",
            text_value="Dr. K. S. Ramanathan"
        ),
        # 3. Event Date
        ElementModification(
            element_id="event_date",
            replacement_type="date",
            date_value="15.11.2026"
        ),
        # 4. No of Days
        ElementModification(
            element_id="num_days",
            replacement_type="text",
            text_value="3 Days"
        ),
        # 5. Event Coordinator
        ElementModification(
            element_id="event_coordinator",
            replacement_type="text",
            text_value="Dr. A. Venkatesh"
        ),
        # 6. Program Type
        ElementModification(
            element_id="program_type",
            replacement_type="text",
            text_value="Hands-on Technical Workshop (Hybrid)"
        ),
        # 7. Boucher / Brochure
        ElementModification(
            element_id="annexure_ii_brochure",
            replacement_type="image",
            image_base64=img_b64,
            image_mode="preserve_aspect"
        ),
        # 8. List of Participants
        ElementModification(
            element_id="annexure_iii_participants",
            replacement_type="table",
            table_value=[
                ["SL.No.", "NAME", "REGISTER NO"],
                ["1", "ALEXANDER HAMILTON", "212223040088"],
                ["2", "BEATRICE POTTER", "212223040089"],
            ]
        ),
        # 9. Photographs
        ElementModification(
            element_id="annexure_iv_photo_1",
            replacement_type="image",
            image_base64=img_b64,
            image_mode="preserve_aspect"
        ),
        # 10. Participants Feedback
        ElementModification(
            element_id="annexure_v_feedback",
            replacement_type="table",
            table_value=[
                ["SL.No.", "NAME", "Feedback"],
                ["1", "ALEXANDER HAMILTON", "Excellent hands-on robotics session!"],
                ["2", "BEATRICE POTTER", "Great insights on embedded firmware."],
            ]
        ),
        # 11. Video & Photos Drive Link
        ElementModification(
            element_id="annexure_vi_drive_link",
            replacement_type="url",
            url_value="https://drive.google.com/drive/folders/TEST_12_FIELDS_DRIVE_LINK_URL"
        ),
        # 12. SDG Covered & PO's
        ElementModification(
            element_id="annexure_vii_description",
            replacement_type="textarea",
            text_value="This workshop focuses on SDG 4 (Quality Education) and SDG 9 (Industry, Innovation and Infrastructure).\nParticipants acquired advanced skills in embedded systems, motor control, and firmware architecture."
        ),
    ]

    res = modify_docx(SAMPLE_PATH, modifications, "all_12_updated.docx")
    assert res.changes_count == 12, f"Expected 12 changes applied, got {res.changes_count}"
    assert res.validation.is_valid is True
    assert res.validation.file_opens is True

    from backend.core.config import PROCESSED_DIR
    out_file = PROCESSED_DIR / res.modified_filename
    assert out_file.exists()

    # Verify physical document contents
    doc = docx.Document(str(out_file))

    # Field 1: Title in P17
    assert "AI & Embedded Robotics Product Engineering Workshop" in doc.paragraphs[17].text
    # Field 2: Resource Person in P20
    assert "Dr. K. S. Ramanathan" in doc.paragraphs[20].text
    # Field 3: Event Date in P21
    assert "15.11.2026" in doc.paragraphs[21].text
    # Field 4: No of Days in P22
    assert "3 Days" in doc.paragraphs[22].text
    # Field 5: Event Coordinator in P23
    assert "Dr. A. Venkatesh" in doc.paragraphs[23].text
    # Field 6: Program Type in P24
    assert "Hands-on Technical Workshop (Hybrid)" in doc.paragraphs[24].text

    # Field 8: Participants Table (Table 1)
    t1 = doc.tables[1]
    assert len(t1.rows) == 3  # Header + 2 data rows
    assert t1.rows[1].cells[1].text.strip() == "ALEXANDER HAMILTON"
    assert t1.rows[1].cells[2].text.strip() == "212223040088"

    # Field 10: Feedback Table (Table 2)
    t2 = doc.tables[2]
    assert len(t2.rows) == 3  # Header + 2 data rows
    assert "Excellent hands-on robotics session!" in t2.rows[1].cells[2].text

    # Field 11: Drive Link Table (Table 3)
    t3 = doc.tables[3]
    assert "https://drive.google.com/drive/folders/TEST_12_FIELDS_DRIVE_LINK_URL" in t3.rows[1].cells[1].text

    # Field 12: Annexure VII description paragraphs
    assert "SDG 4 (Quality Education)" in doc.paragraphs[123].text

    # Verify unselected cover elements remain intact
    assert "SAVEETHA ENGINEERING COLLEGE" in doc.paragraphs[12].text
    assert "ODD SEMESTER" in doc.paragraphs[15].text

def test_modify_fields_by_aliases():
    """Verify that friendly aliases (e.g. 'title_of_the_event', 'no_of_days', 'video_photos_drive_link') work seamlessly."""
    modifications = [
        ElementModification(
            element_id="title_of_the_event",
            replacement_type="text",
            text_value="NextGen Embedded Systems"
        ),
        ElementModification(
            element_id="no_of_days",
            replacement_type="text",
            text_value="5 Days"
        ),
        ElementModification(
            element_id="video_photos_drive_link",
            replacement_type="url",
            url_value="https://drive.google.com/drive/folders/ALIAS_LINK_SUCCESS"
        ),
    ]
    res = modify_docx(SAMPLE_PATH, modifications, "alias_test.docx")
    assert res.changes_count == 3
    assert res.validation.is_valid is True

    from backend.core.config import PROCESSED_DIR
    out_file = PROCESSED_DIR / res.modified_filename
    doc = docx.Document(str(out_file))

    assert "NextGen Embedded Systems" in doc.paragraphs[17].text
    assert "5 Days" in doc.paragraphs[22].text
    assert "https://drive.google.com/drive/folders/ALIAS_LINK_SUCCESS" in doc.tables[3].rows[1].cells[1].text

