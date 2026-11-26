import shutil
from pathlib import Path
import docx
import pytest

from backend.services.analyzer import (
    analyze_docx,
    _evaluate_sample_report_signals,
    _is_sample_report,
    _detect_document_category,
)
from backend.services.modifier import modify_docx
from backend.models.schemas import ElementModification

SAMPLE_PATH = Path("sample/Idea to Complete Electronics Product Development Lifecycle report.docx")
ACTIVITY_PATH = Path("backend/tests/fixtures/Activity_on_17.11.25.docx")

# ----------------------------------------------------------------------------
# TEST A: ORIGINAL SAMPLE REPORT STILL DETECTS ALL 12 FIELDS & WORKS
# ----------------------------------------------------------------------------
def test_original_sample_report_classification_and_modification():
    """Verify the original event-report sample scores 5/5, detects all 12 fields, and modifies cleanly."""
    assert SAMPLE_PATH.exists()
    doc = docx.Document(str(SAMPLE_PATH))

    is_sample, score, signals = _evaluate_sample_report_signals(doc)
    assert is_sample is True
    assert score >= 4.0
    assert "sample_title_signature" in signals
    assert "institution_signature" in signals
    assert "structural_volume_signature" in signals

    analysis = analyze_docx(SAMPLE_PATH, "sample_test_id", SAMPLE_PATH.name)
    event_fields = [e for e in analysis.elements if e.category == "EVENT_DETAILS"]
    assert len(event_fields) >= 12

    elem_map = {e.id: e for e in event_fields}
    assert "event_title" in elem_map
    assert "resource_person_ref" in elem_map
    assert "event_date" in elem_map
    assert "num_days" in elem_map
    assert "event_coordinator" in elem_map
    assert "program_type" in elem_map
    assert "annexure_ii_brochure" in elem_map
    assert "annexure_iii_participants" in elem_map
    assert "annexure_iv_photo_1" in elem_map
    assert "annexure_v_feedback" in elem_map
    assert "annexure_vi_drive_link" in elem_map
    assert "annexure_vii_description" in elem_map

    # Test modification
    mods = [
        ElementModification(
            element_id="event_date",
            replacement_type="date",
            date_value="12.12.2026"
        )
    ]
    res = modify_docx(SAMPLE_PATH, mods, "sample_modified.docx")
    assert res.changes_count == 1
    assert res.validation.is_valid is True

# ----------------------------------------------------------------------------
# TEST B: ACTIVITY ON 17.11.25.DOCX DOES NOT TRIGGER SAMPLE OR FABRICATE VALUES
# ----------------------------------------------------------------------------
def test_activity_coursework_document_classification():
    """
    Verify that Activity on 17.11.25.docx:
    1. Does NOT trigger sample-report analysis.
    2. Is classified as ACADEMIC_COURSEWORK.
    3. Does NOT display fabricated values (29.08.2026, 1 Days, Dr.M.Yuvaraj).
    4. Does NOT invent event report fields (Title of the Event, Event Coordinator, etc.).
    5. Displays unsupported notes informing the user.
    """
    assert ACTIVITY_PATH.exists()
    doc = docx.Document(str(ACTIVITY_PATH))

    is_sample, score, signals = _evaluate_sample_report_signals(doc)
    assert is_sample is False
    assert score == 0.0

    full_text = " ".join([p.text for p in doc.paragraphs])
    cat = _detect_document_category(doc, full_text)
    assert cat == "ACADEMIC_COURSEWORK"

    analysis = analyze_docx(ACTIVITY_PATH, "activity_test_id", ACTIVITY_PATH.name)
    elem_ids = {e.id for e in analysis.elements}

    # CRITICAL: Must NOT contain any event report fields!
    assert "event_title" not in elem_ids
    assert "event_coordinator" not in elem_ids
    assert "resource_person_ref" not in elem_ids
    assert "num_days" not in elem_ids
    assert "program_type" not in elem_ids
    assert "annexure_ii_brochure" not in elem_ids
    assert "annexure_iii_participants" not in elem_ids
    assert "annexure_vi_drive_link" not in elem_ids

    # CRITICAL: Must NOT contain any fabricated sample values!
    for elem in analysis.elements:
        val_str = str(elem.current_value)
        assert "29.08.2026" not in val_str
        assert "1 Days" not in val_str
        assert "Dr.M.Yuvaraj" not in val_str
        assert "drive.google.com" not in val_str

    # Must contain honest coursework metadata and question blocks
    assert "doc_metadata_academic_year" in elem_ids
    assert "doc_metadata_semester" in elem_ids
    assert "doc_metadata_date" in elem_ids

    elem_map = {e.id: e for e in analysis.elements}
    assert elem_map["doc_metadata_date"].label == "Document Date"
    assert elem_map["doc_metadata_date"].current_value == "17.11.2025"

    # Verify unsupported notes
    assert analysis.unsupported_notes is not None
    assert any("coursework" in n.lower() or "assignment" in n.lower() for n in analysis.unsupported_notes)

# ----------------------------------------------------------------------------
# TEST C: UNRELATED DOCX WITH SIMILAR PARAGRAPH COUNT DOES NOT TRIGGER SAMPLE
# ----------------------------------------------------------------------------
def test_unrelated_docx_with_high_paragraph_count(tmp_path: Path):
    """
    Test an unrelated document that happens to have 140 paragraphs (like the sample),
    e.g. an academic literature review or essay.
    It must NOT trigger sample detection or invent event report fields.
    """
    doc_path = tmp_path / "long_literature_review.docx"
    doc = docx.Document()

    doc.add_heading("A Review of Machine Learning Algorithms in Power Systems", level=1)
    for i in range(140):
        doc.add_paragraph(
            f"Section {i // 10 + 1}.{i % 10 + 1}: Paragraph describing transformer architectures, "
            f"grid stability calculations, voltage fluctuations, and neural network training parameters."
        )

    doc.save(str(doc_path))

    is_sample, score, signals = _evaluate_sample_report_signals(doc)
    assert is_sample is False
    assert score < 4.0

    analysis = analyze_docx(doc_path, "long_doc_id", doc_path.name)
    elem_ids = {e.id for e in analysis.elements}

    # Must NOT have sample-specific fields
    assert "event_coordinator" not in elem_ids
    assert "annexure_vi_drive_link" not in elem_ids
    for elem in analysis.elements:
        val_str = str(elem.current_value)
        assert "29.08.2026" not in val_str
        assert "Dr.M.Yuvaraj" not in val_str
        assert "1 Days" not in val_str

# ----------------------------------------------------------------------------
# TEST D: RENAMED COPY OF ORIGINAL SAMPLE CLASSIFIED BY CONTENT/STRUCTURE
# ----------------------------------------------------------------------------
def test_renamed_copy_of_sample_report(tmp_path: Path):
    """
    A copy of the sample report with an arbitrary unrelated filename
    must still be classified as the sample report based on its content & structure.
    """
    renamed_path = tmp_path / "Completely_Random_File_Name_9988.docx"
    shutil.copyfile(str(SAMPLE_PATH), str(renamed_path))

    doc = docx.Document(str(renamed_path))
    is_sample, score, signals = _evaluate_sample_report_signals(doc)
    assert is_sample is True
    assert score >= 4.0

    analysis = analyze_docx(renamed_path, "renamed_doc_id", renamed_path.name)
    event_fields = [e for e in analysis.elements if e.category == "EVENT_DETAILS"]
    assert len(event_fields) >= 12

    elem_map = {e.id: e for e in event_fields}
    assert "event_title" in elem_map
    assert "Idea to Complete" in str(elem_map["event_title"].current_value)

# ----------------------------------------------------------------------------
# TEST E: UNCERTAIN DOCUMENT CLASSIFICATION FALLS BACK SAFELY
# ----------------------------------------------------------------------------
def test_uncertain_document_falls_back_safely(tmp_path: Path):
    """
    A short internal memo with generic lines (uncertain category).
    Must NOT invent event metadata or fabricate values.
    """
    doc_path = tmp_path / "department_memo.docx"
    doc = docx.Document()

    doc.add_paragraph("Department Notice")
    doc.add_paragraph("Date: 25.10.2026")
    doc.add_paragraph("Subject: Lab Maintenance Schedule")
    doc.add_paragraph("All faculty members are requested to complete system audits by Friday.")

    doc.save(str(doc_path))

    analysis = analyze_docx(doc_path, "memo_id", doc_path.name)
    elem_ids = {e.id for e in analysis.elements}

    # Should not fabricate event title or event coordinator
    assert "event_title" not in elem_ids
    assert "event_coordinator" not in elem_ids

    # Should not fabricate sample values
    for elem in analysis.elements:
        val_str = str(elem.current_value)
        assert "29.08.2026" not in val_str
        assert "Dr.M.Yuvaraj" not in val_str
        assert "1 Days" not in val_str
