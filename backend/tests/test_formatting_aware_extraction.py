import pytest
from pathlib import Path
import docx
from docx.shared import Pt, RGBColor
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.opc.constants import RELATIONSHIP_TYPE

from backend.services.analyzer import (
    analyze_docx,
    extract_paragraph_segments,
    _clean_text_preserve_tabs,
    _detect_formatting_transition,
    _match_field_definition,
)
from backend.services.modifier import modify_docx, _update_field_paragraph_safe
from backend.models.schemas import ElementModification
from backend.core.config import PROCESSED_DIR

def _add_hyperlink_helper(paragraph, url: str, text: str):
    part = paragraph.part
    r_id = part.relate_to(url, RELATIONSHIP_TYPE.HYPERLINK, is_external=True)
    hyperlink = OxmlElement('w:hyperlink')
    hyperlink.set(qn('r:id'), r_id)
    new_run = OxmlElement('w:r')
    rPr = OxmlElement('w:rPr')
    u = OxmlElement('w:u')
    u.set(qn('w:val'), 'single')
    rPr.append(u)
    new_run.append(rPr)
    t = OxmlElement('w:t')
    t.text = text
    new_run.append(t)
    hyperlink.append(new_run)
    paragraph._p.append(hyperlink)
    return hyperlink


# ============================================================================
# SCENARIO 1: Label split across multiple runs (<w:r>)
# ============================================================================
def test_scenario_1_split_run_label(tmp_path: Path):
    doc_path = tmp_path / "scenario_1_split_runs.docx"
    doc = docx.Document()
    doc.add_paragraph("ANNUAL EVENT REPORT")

    p = doc.add_paragraph()
    r0 = p.add_run("Title "); r0.bold = True
    r1 = p.add_run("of "); r1.bold = True
    r2 = p.add_run("the "); r2.bold = True
    r3 = p.add_run("Event: "); r3.bold = True
    r4 = p.add_run("Robotics & AI Symposium"); r4.bold = False

    p_coord = doc.add_paragraph()
    r_c0 = p_coord.add_run("Event Coordinator: "); r_c0.bold = True
    r_c1 = p_coord.add_run("Dr. Alan Turing"); r_c1.bold = False

    doc.save(str(doc_path))

    analysis = analyze_docx(doc_path, "sc1", doc_path.name)
    elem_map = {e.id: e for e in analysis.elements}

    assert "event_title" in elem_map
    assert elem_map["event_title"].current_value == "Robotics & AI Symposium"
    assert elem_map["event_title"].element_ref.get("label_runs_count") == 4

    # Modification
    mods = [
        ElementModification(
            element_id="event_title",
            replacement_type="text",
            text_value="Quantum Computing Workshop"
        )
    ]
    res = modify_docx(doc_path, mods, doc_path.name)
    assert res.changes_count == 1
    assert res.validation.is_valid is True

    mod_doc = docx.Document(str(PROCESSED_DIR / res.modified_filename))
    mod_p = mod_doc.paragraphs[1]
    # Runs 0-3 must be preserved
    assert mod_p.runs[0].text == "Title " and mod_p.runs[0].bold is True
    assert mod_p.runs[1].text == "of " and mod_p.runs[1].bold is True
    assert mod_p.runs[2].text == "the " and mod_p.runs[2].bold is True
    assert mod_p.runs[3].text == "Event: " and mod_p.runs[3].bold is True
    assert mod_p.runs[4].text == "Quantum Computing Workshop" and mod_p.runs[4].bold is False


# ============================================================================
# SCENARIO 2: Bold label followed by regular value without colon
# ============================================================================
def test_scenario_2_bold_transition_no_colon(tmp_path: Path):
    doc_path = tmp_path / "scenario_2_bold_transition.docx"
    doc = docx.Document()
    doc.add_paragraph("SEMINAR REPORT")

    p = doc.add_paragraph()
    r0 = p.add_run("Resource Person"); r0.bold = True
    r1 = p.add_run(" Dr. Ada Lovelace"); r1.bold = False

    p2 = doc.add_paragraph()
    r2_0 = p2.add_run("Event Date: "); r2_0.bold = True
    r2_1 = p2.add_run("15.11.2026"); r2_1.bold = False

    doc.save(str(doc_path))

    analysis = analyze_docx(doc_path, "sc2", doc_path.name)
    elem_map = {e.id: e for e in analysis.elements}

    assert "resource_person_ref" in elem_map
    assert "Ada Lovelace" in elem_map["resource_person_ref"].current_value
    assert elem_map["resource_person_ref"].formatting_metadata["is_bold"] is True

    # Modify
    mods = [
        ElementModification(
            element_id="resource_person_ref",
            replacement_type="text",
            text_value="Prof. Claude Shannon"
        )
    ]
    res = modify_docx(doc_path, mods, doc_path.name)
    assert res.changes_count == 1

    mod_doc = docx.Document(str(PROCESSED_DIR / res.modified_filename))
    mod_p = mod_doc.paragraphs[1]
    assert mod_p.runs[0].text == "Resource Person" and mod_p.runs[0].bold is True
    assert "Claude Shannon" in mod_p.runs[1].text and mod_p.runs[1].bold is False


# ============================================================================
# SCENARIO 3: Mixed fonts and sizes within one paragraph
# ============================================================================
def test_scenario_3_mixed_fonts_and_sizes(tmp_path: Path):
    doc_path = tmp_path / "scenario_3_mixed_fonts.docx"
    doc = docx.Document()
    doc.add_paragraph("WORKSHOP EVENT REPORT")

    p = doc.add_paragraph()
    r0 = p.add_run("Event Coordinator: ")
    r0.font.name = "Arial"
    r0.font.size = Pt(14)
    r0.bold = True

    r1 = p.add_run("Dr. Alan Turing")
    r1.font.name = "Calibri"
    r1.font.size = Pt(11)
    r1.bold = False

    doc.save(str(doc_path))

    analysis = analyze_docx(doc_path, "sc3", doc_path.name)
    elem_map = {e.id: e for e in analysis.elements}
    assert "event_coordinator" in elem_map
    fmt = elem_map["event_coordinator"].formatting_metadata
    assert fmt["is_bold"] is True
    assert fmt["font_name"] == "Arial"
    assert fmt["font_size_pt"] == 14.0

    # Modify
    mods = [
        ElementModification(
            element_id="event_coordinator",
            replacement_type="text",
            text_value="Dr. Barbara Liskov"
        )
    ]
    res = modify_docx(doc_path, mods, doc_path.name)
    mod_doc = docx.Document(str(PROCESSED_DIR / res.modified_filename))
    mod_p = mod_doc.paragraphs[1]
    assert mod_p.runs[0].text == "Event Coordinator: "
    assert mod_p.runs[0].font.name == "Arial"
    assert mod_p.runs[0].font.size == Pt(14)
    assert mod_p.runs[0].bold is True
    assert mod_p.runs[1].text == "Dr. Barbara Liskov"


# ============================================================================
# SCENARIO 4: Italic and underlined labels
# ============================================================================
def test_scenario_4_italic_and_underlined_labels(tmp_path: Path):
    doc_path = tmp_path / "scenario_4_italic_underline.docx"
    doc = docx.Document()
    doc.add_paragraph("CONFERENCE REPORT")

    p = doc.add_paragraph()
    r0 = p.add_run("Program Type: ")
    r0.italic = True
    r0.underline = True

    r1 = p.add_run("Hands-on Workshop")
    r1.italic = False
    r1.underline = False

    doc.save(str(doc_path))

    analysis = analyze_docx(doc_path, "sc4", doc_path.name)
    elem_map = {e.id: e for e in analysis.elements}
    assert "program_type" in elem_map
    fmt = elem_map["program_type"].formatting_metadata
    assert fmt["is_italic"] is True
    assert fmt["is_underline"] is True

    # Modify
    mods = [
        ElementModification(
            element_id="program_type",
            replacement_type="text",
            text_value="Faculty Development Program"
        )
    ]
    res = modify_docx(doc_path, mods, doc_path.name)
    mod_doc = docx.Document(str(PROCESSED_DIR / res.modified_filename))
    mod_p = mod_doc.paragraphs[1]
    assert mod_p.runs[0].text == "Program Type: "
    assert mod_p.runs[0].italic is True
    assert mod_p.runs[0].underline is True
    assert mod_p.runs[1].text == "Faculty Development Program"


# ============================================================================
# SCENARIO 5: Key-value tables with mixed formatting
# ============================================================================
def test_scenario_5_table_mixed_formatting(tmp_path: Path):
    doc_path = tmp_path / "scenario_5_table_mixed.docx"
    doc = docx.Document()
    doc.add_paragraph("SYMPOSIUM REPORT")

    t = doc.add_table(rows=2, cols=2)
    # Row 0
    t.rows[0].cells[0].paragraphs[0].add_run("Title of the Event").bold = True
    t.rows[0].cells[1].paragraphs[0].add_run("Autonomous Systems Summit")
    # Row 1
    t.rows[1].cells[0].paragraphs[0].add_run("Event Date").bold = True
    t.rows[1].cells[1].paragraphs[0].add_run("25.12.2026")

    doc.save(str(doc_path))

    analysis = analyze_docx(doc_path, "sc5", doc_path.name)
    elem_map = {e.id: e for e in analysis.elements}
    assert "event_title" in elem_map
    assert "event_date" in elem_map
    assert elem_map["event_date"].current_value == "25.12.2026"

    # Modify
    mods = [
        ElementModification(
            element_id="event_date",
            replacement_type="date",
            date_value="01.01.2027"
        )
    ]
    res = modify_docx(doc_path, mods, doc_path.name)
    mod_doc = docx.Document(str(PROCESSED_DIR / res.modified_filename))
    assert mod_doc.tables[0].rows[1].cells[1].text.strip() == "01.01.2027"
    assert mod_doc.tables[0].rows[1].cells[0].paragraphs[0].runs[0].bold is True


# ============================================================================
# SCENARIO 6: Tab-separated fields (\t)
# ============================================================================
def test_scenario_6_tab_separated_fields(tmp_path: Path):
    doc_path = tmp_path / "scenario_6_tabs.docx"
    doc = docx.Document()
    doc.add_paragraph("EVENT REPORT")

    doc.add_paragraph("Title of the Event\t:\tInternational Tech Conclave")
    doc.add_paragraph("Event Date\t\t\t:\t29.08.2026")
    doc.add_paragraph("No of Days\t\t\t3 Days")

    doc.save(str(doc_path))

    analysis = analyze_docx(doc_path, "sc6", doc_path.name)
    elem_map = {e.id: e for e in analysis.elements}

    assert "event_title" in elem_map
    assert elem_map["event_title"].current_value == "International Tech Conclave"
    assert "event_date" in elem_map
    assert elem_map["event_date"].current_value == "29.08.2026"
    assert "num_days" in elem_map
    assert elem_map["num_days"].current_value == "3 Days"

    # Modify
    mods = [
        ElementModification(
            element_id="event_date",
            replacement_type="date",
            date_value="30.09.2026"
        )
    ]
    res = modify_docx(doc_path, mods, doc_path.name)
    mod_doc = docx.Document(str(PROCESSED_DIR / res.modified_filename))
    p_date = mod_doc.paragraphs[2]
    assert "Event Date" in p_date.text
    assert "\t" in p_date.text
    assert "30.09.2026" in p_date.text


# ============================================================================
# SCENARIO 7: Hyperlinks (No duplicate text, clean target replacement)
# ============================================================================
def test_scenario_7_hyperlink_update(tmp_path: Path):
    doc_path = tmp_path / "scenario_7_hyperlink.docx"
    doc = docx.Document()
    doc.add_paragraph("EVENT DETAILS REPORT")

    p = doc.add_paragraph()
    r = p.add_run("Video & Photos Drive Link : ")
    r.bold = True
    old_url = "https://drive.google.com/drive/folders/old_folder_123"
    _add_hyperlink_helper(p, old_url, old_url)

    doc.save(str(doc_path))

    analysis = analyze_docx(doc_path, "sc7", doc_path.name)
    elem_map = {e.id: e for e in analysis.elements}
    assert "annexure_vi_drive_link" in elem_map
    assert elem_map["annexure_vi_drive_link"].replacement_type == "url"
    assert elem_map["annexure_vi_drive_link"].element_ref.get("is_hyperlink") is True

    # Modify with new URL
    new_url = "https://drive.google.com/drive/folders/new_folder_999"
    mods = [
        ElementModification(
            element_id="annexure_vi_drive_link",
            replacement_type="url",
            url_value=new_url
        )
    ]
    res = modify_docx(doc_path, mods, doc_path.name)
    assert res.changes_count == 1

    mod_doc = docx.Document(str(PROCESSED_DIR / res.modified_filename))
    mod_p = mod_doc.paragraphs[1]
    # Verify label run preserved
    assert mod_p.runs[0].text == "Video & Photos Drive Link : "
    assert mod_p.runs[0].bold is True
    # Verify hyperlink target and text updated without duplicate text
    hls = mod_p._p.xpath('.//w:hyperlink')
    assert len(hls) == 1
    r_id = hls[0].attrib.get('{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id')
    assert mod_doc.part.rels[r_id].target_ref == new_url
    t_text = "".join(hls[0].xpath('.//w:t/text()'))
    assert t_text == new_url
    assert old_url not in mod_p.text


# ============================================================================
# SCENARIO 8: Headers and footers traversal
# ============================================================================
def test_scenario_8_headers_and_footers(tmp_path: Path):
    doc_path = tmp_path / "scenario_8_header_footer.docx"
    doc = docx.Document()
    sec = doc.sections[0]

    # Header with institution name
    hdr_p = sec.header.paragraphs[0]
    hdr_p.text = "SAVEETHA INSTITUTE OF SCIENCE AND TECHNOLOGY"

    # Body paragraphs
    doc.add_paragraph("CONFERENCE PROCEEDINGS")
    doc.add_paragraph("Title of the Event: National AI Conclave")

    # Footer with date
    ftr_p = sec.footer.paragraphs[0]
    ftr_p.text = "Event Date: 12.12.2026"

    doc.save(str(doc_path))

    analysis = analyze_docx(doc_path, "sc8", doc_path.name)
    elem_map = {e.id: e for e in analysis.elements}

    assert "institution_name" in elem_map
    assert "Header" in elem_map["institution_name"].location
    assert "SAVEETHA" in elem_map["institution_name"].current_value

    assert "event_date" in elem_map
    assert "Footer" in elem_map["event_date"].location
    assert elem_map["event_date"].current_value == "12.12.2026"

    # Modify footer date
    mods = [
        ElementModification(
            element_id="event_date",
            replacement_type="date",
            date_value="15.12.2026"
        )
    ]
    res = modify_docx(doc_path, mods, doc_path.name)
    mod_doc = docx.Document(str(PROCESSED_DIR / res.modified_filename))
    mod_ftr_p = mod_doc.sections[0].footer.paragraphs[0]
    assert "15.12.2026" in mod_ftr_p.text


# ============================================================================
# SCENARIO 9: Multi-section documents with repeated headers
# ============================================================================
def test_scenario_9_multi_section_document(tmp_path: Path):
    doc_path = tmp_path / "scenario_9_sections.docx"
    doc = docx.Document()

    # Section 1
    sec1 = doc.sections[0]
    sec1.header.paragraphs[0].text = "DEPARTMENT OF ELECTRONICS - EVENT REPORT"
    doc.add_paragraph("Title of the Event: VLSI Design Workshop")

    # Section 2
    doc.add_section()
    doc.add_paragraph("Event Coordinator: Dr. Grace Hopper")

    doc.save(str(doc_path))

    analysis = analyze_docx(doc_path, "sc9", doc_path.name)
    elem_map = {e.id: e for e in analysis.elements}
    assert "event_title" in elem_map
    assert "event_coordinator" in elem_map


# ============================================================================
# SCENARIO 10: Academic coursework classification (Activity on 17.11.25.docx)
# ============================================================================
def test_scenario_10_academic_coursework_safeguard():
    coursework_path = Path("backend/tests/fixtures/Activity_on_17.11.25.docx")
    assert coursework_path.exists()

    analysis = analyze_docx(coursework_path, "sc10", coursework_path.name)

    # Must NOT return false event fields
    elem_ids = [e.id for e in analysis.elements]
    assert "event_title" not in elem_ids
    assert "resource_person_ref" not in elem_ids
    assert "event_coordinator" not in elem_ids
    assert "annexure_ii_brochure" not in elem_ids

    # Must contain coursework metadata / question blocks
    assert any("academic_year" in e.id or "metadata" in e.id for e in analysis.elements)


# ============================================================================
# SCENARIO 11: Original sample report regression
# ============================================================================
def test_scenario_11_sample_report_regression():
    sample_path = Path("sample/Idea to Complete Electronics Product Development Lifecycle report.docx")
    assert sample_path.exists()

    analysis = analyze_docx(sample_path, "sc11", sample_path.name)
    elem_map = {e.id: e for e in analysis.elements}

    # All 12 fields must be detected
    expected_fields = [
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
    for f in expected_fields:
        assert f in elem_map, f"Field '{f}' missing from sample report"

    # Test modification of Title and Coordinator
    mods = [
        ElementModification(
            element_id="event_title",
            replacement_type="text",
            text_value="Updated Sample Event Title 2026"
        ),
        ElementModification(
            element_id="event_coordinator",
            replacement_type="text",
            text_value="Dr. Test Coordinator"
        )
    ]
    res = modify_docx(sample_path, mods, sample_path.name)
    assert res.changes_count >= 2
    assert res.validation.is_valid is True


# ============================================================================
# SCENARIO 12: Generic unformatted documents with no event metadata
# ============================================================================
def test_scenario_12_generic_document_without_event_metadata(tmp_path: Path):
    doc_path = tmp_path / "scenario_12_generic.docx"
    doc = docx.Document()

    doc.add_paragraph("MEMORANDUM")
    doc.add_paragraph("To: All Staff Members")
    doc.add_paragraph("From: Operations Management")
    doc.add_paragraph("This memorandum serves as a general reminder regarding policy updates.")
    doc.add_paragraph("Please review the standard guidelines in the employee portal.")

    doc.save(str(doc_path))

    analysis = analyze_docx(doc_path, "sc12", doc_path.name)
    elem_ids = [e.id for e in analysis.elements]

    # Must NOT invent false event fields
    assert "event_title" not in elem_ids
    assert "event_coordinator" not in elem_ids
    assert "annexure_ii_brochure" not in elem_ids
    assert "annexure_iii_participants" not in elem_ids
