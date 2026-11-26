import pytest
from pathlib import Path
import docx
from backend.services.modifier import modify_docx
from backend.models.schemas import ElementModification
from backend.services.analyzer import analyze_docx

SAMPLE_PATH = Path("sample/Idea to Complete Electronics Product Development Lifecycle report.docx")

def test_modify_docx_text_and_date():
    mods = [
        ElementModification(
            element_id="event_title",
            replacement_type="text",
            text_value="Innovative IoT Product Engineering"
        ),
        ElementModification(
            element_id="event_date",
            replacement_type="date",
            date_value="12.12.2026"
        ),
        ElementModification(
            element_id="event_coordinator",
            replacement_type="text",
            text_value="Dr. S. Ramesh"
        ),
    ]

    res = modify_docx(SAMPLE_PATH, mods, "updated_test.docx")
    assert res.changes_count == 3
    assert res.validation.is_valid is True
    assert res.validation.unselected_elements_preserved is True

    # Re-analyze output document to assert real modification
    from backend.core.config import PROCESSED_DIR
    out_file = PROCESSED_DIR / res.modified_filename
    assert out_file.exists()

    new_analysis = analyze_docx(out_file, "mod_test", res.modified_filename)
    new_elems = {e.id: e for e in new_analysis.elements}

    assert "Innovative IoT Product Engineering" in str(new_elems["event_title"].current_value)
    assert "12.12.2026" in str(new_elems["event_date"].current_value)
    assert "Dr. S. Ramesh" in str(new_elems["event_coordinator"].current_value)

    # Unselected field preservation check
    assert "SAVEETHA ENGINEERING COLLEGE" in str(new_elems["institution_name"].current_value)
    assert "ODD SEMESTER" in str(new_elems["academic_year"].current_value)

def test_modify_docx_table_editing():
    mods = [
        ElementModification(
            element_id="annexure_iii_participants",
            replacement_type="table",
            table_value=[
                ["SL.No.", "NAME", "REGISTER NO"],
                ["1", "JOHN DOE", "212223040001"],
                ["2", "JANE DOE", "212223040002"],
                ["3", "NEW PARTICIPANT", "009988776655"]
            ]
        )
    ]

    res = modify_docx(SAMPLE_PATH, mods, "table_updated.docx")
    assert res.changes_count == 1
    assert res.validation.is_valid is True

    from backend.core.config import PROCESSED_DIR
    out_file = PROCESSED_DIR / res.modified_filename
    doc = docx.Document(str(out_file))
    t1 = doc.tables[1]
    
    # 1 header row + 3 data rows = 4 rows
    assert len(t1.rows) == 4
    assert t1.rows[1].cells[1].text.strip() == "JOHN DOE"
    # Verify register number preserved as string with leading zeroes
    assert t1.rows[3].cells[2].text.strip() == "009988776655"
