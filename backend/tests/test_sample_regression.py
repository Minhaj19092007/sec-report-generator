import io
import pytest
from pathlib import Path
from PIL import Image
import docx

from backend.services.analyzer import analyze_docx
from backend.services.modifier import modify_docx
from backend.models.schemas import ElementModification

SAMPLE_PATH = Path("sample/Idea to Complete Electronics Product Development Lifecycle report.docx")

def test_sample_report_full_regression():
    """Verify that analyzing the standard sample report produces all expected elements and categories."""
    assert SAMPLE_PATH.exists()
    analysis = analyze_docx(SAMPLE_PATH, "sample_regression_id", SAMPLE_PATH.name)

    assert analysis.document_id == "sample_regression_id"
    assert analysis.file_type == "docx"
    assert analysis.summary.total_elements >= 30
    assert analysis.summary.editable_elements >= 20

    elem_map = {e.id: e for e in analysis.elements}

    # Verify 12 core Event Details fields exist
    expected_12 = [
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
    for fid in expected_12:
        assert fid in elem_map, f"Missing 12-field member: {fid}"
        assert elem_map[fid].category == "EVENT_DETAILS"
        assert elem_map[fid].is_editable is True

    # Verify specific sample values are extracted accurately
    assert "Idea to Complete Electronic Product Development Lifecycle" in str(elem_map["event_title"].current_value)
    assert "29.08.2026" in str(elem_map["event_date"].current_value)
    assert "1 Days" in str(elem_map["num_days"].current_value)
    assert "Yuvaraj" in str(elem_map["event_coordinator"].current_value)
    assert "Seminar" in str(elem_map["program_type"].current_value)
    assert "https://drive.google.com" in str(elem_map["annexure_vi_drive_link"].current_value)

    # Verify branding and cover elements
    assert "cover_logo_first" in elem_map
    assert "cover_main_heading" in elem_map
    assert "institution_name" in elem_map
    assert "SAVEETHA ENGINEERING COLLEGE" in str(elem_map["institution_name"].current_value)

    # Verify annexure tables
    assert "annexure_i_resource_person" in elem_map
    assert "annexure_iii_participants" in elem_map
    assert "annexure_v_feedback" in elem_map

    # Test modification on sample report
    mod = [
        ElementModification(
            element_id="event_date",
            replacement_type="date",
            date_value="30.09.2026"
        )
    ]
    res = modify_docx(SAMPLE_PATH, mod, "regression_modified.docx")
    assert res.changes_count == 1
    assert res.validation.is_valid is True

def test_adaptive_analyzer_on_sample_report():
    """Verify that the adaptive analyzer (without fast-path) also successfully detects core fields from the sample report."""
    from backend.services.analyzer import _analyze_adaptive_docx
    doc = docx.Document(str(SAMPLE_PATH))
    file_size = SAMPLE_PATH.stat().st_size
    analysis = _analyze_adaptive_docx(doc, SAMPLE_PATH, "adaptive_sample_id", SAMPLE_PATH.name, file_size)

    elem_map = {e.id: e for e in analysis.elements}
    assert "event_title" in elem_map
    assert "event_date" in elem_map
    assert "event_coordinator" in elem_map
    assert "num_days" in elem_map
    assert "program_type" in elem_map
    assert "annexure_iii_participants" in elem_map
    assert "annexure_v_feedback" in elem_map

    assert "29.08.2026" in str(elem_map["event_date"].current_value)
    assert "Yuvaraj" in str(elem_map["event_coordinator"].current_value)
    assert elem_map["event_date"].confidence == "high"

