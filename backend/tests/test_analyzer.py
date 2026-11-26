import pytest
from pathlib import Path
from backend.services.analyzer import analyze_document, analyze_docx

SAMPLE_PATH = Path("sample/Idea to Complete Electronics Product Development Lifecycle report.docx")

def test_analyze_docx_sample_structure():
    assert SAMPLE_PATH.exists(), "Sample docx must exist for tests"
    res = analyze_docx(SAMPLE_PATH, "test_doc_id", "sample_report.docx")

    assert res.document_id == "test_doc_id"
    assert res.file_type == "docx"
    assert res.summary.total_elements >= 30
    assert res.summary.images_count >= 10
    assert res.summary.tables_count >= 3
    assert res.summary.links_count >= 1

    elem_ids = {e.id for e in res.elements}

    # Verify expected event details detection
    assert "cover_main_heading" in elem_ids
    assert "event_title" in elem_ids
    assert "event_date" in elem_ids
    assert "event_coordinator" in elem_ids
    assert "institution_name" in elem_ids
    assert "academic_year" in elem_ids

    # Verify Annexures detection
    assert "annexure_i_resource_person" in elem_ids
    assert "annexure_ii_brochure" in elem_ids
    assert "annexure_iii_participants" in elem_ids
    assert "annexure_iv_photo_1" in elem_ids
    assert "annexure_v_feedback" in elem_ids
    assert "annexure_vi_drive_link" in elem_ids
    assert "annexure_vii_description" in elem_ids

    # Check specific values
    elem_dict = {e.id: e for e in res.elements}
    assert "29.08.2026" in str(elem_dict["event_date"].current_value)
    assert "Yuvaraj" in str(elem_dict["event_coordinator"].current_value)
    assert "https://drive.google.com" in str(elem_dict["annexure_vi_drive_link"].current_value)

    # Check participant table structure
    part_elem = elem_dict["annexure_iii_participants"]
    assert part_elem.table_metadata is not None
    assert part_elem.table_metadata["row_count"] >= 50
    assert "REGISTER NO" in part_elem.table_metadata["headers"]
