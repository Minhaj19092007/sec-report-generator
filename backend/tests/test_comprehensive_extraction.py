import io
import pytest
from pathlib import Path
from PIL import Image
import docx
from docx.oxml import OxmlElement
from docx.oxml.ns import qn, nsdecls
from docx.oxml import parse_xml

from backend.services.extractor import DocumentExtractor
from backend.services.ai_understanding import AIUnderstandingEngine
from backend.services.analyzer import analyze_docx
from backend.services.modifier import modify_docx
from backend.core.config import PROCESSED_DIR
from backend.models.schemas import ElementModification

SAMPLE_PATH = Path("sample/Idea to Complete Electronics Product Development Lifecycle report.docx")
COURSEWORK_PATH = Path("backend/tests/fixtures/Activity_on_17.11.25.docx")

def test_comprehensive_extractor_sample_report():
    """Verify that DocumentExtractor extracts all 360+ segments from the official sample report."""
    assert SAMPLE_PATH.exists()
    extractor = DocumentExtractor(SAMPLE_PATH)
    segments, diagnostics = extractor.extract_all()

    assert diagnostics.extraction_status == "SUCCESS"
    assert diagnostics.total_paragraphs_discovered > 140
    assert diagnostics.text_bearing_paragraphs > 80
    assert diagnostics.tables_count >= 4
    assert diagnostics.table_cells_count > 100
    assert len(segments) >= 270

    # Verify run metadata and formatting preservation
    bold_segments = [s for s in segments if s.formatting.is_bold]
    assert len(bold_segments) > 10

    # Verify Drive link text is captured in segments
    assert any("drive.google.com" in s.raw_text for s in segments)

def test_comprehensive_extractor_coursework():
    """Verify that DocumentExtractor extracts all text from the coursework doc without loss."""
    assert COURSEWORK_PATH.exists()
    extractor = DocumentExtractor(COURSEWORK_PATH)
    segments, diagnostics = extractor.extract_all()

    assert diagnostics.extraction_status == "SUCCESS"
    assert diagnostics.total_paragraphs_discovered >= 15
    assert len(segments) >= 15

    # Check key coursework questions are preserved
    texts = [s.raw_text for s in segments]
    full = " ".join(texts)
    assert "Digital Electronics" in full
    assert "19EE404" in full
    assert "complement" in full.lower()

def test_nested_tables_and_textboxes_extraction(tmp_path):
    """Synthetic test document containing nested tables, text boxes, and headers/footers."""
    doc = docx.Document()
    sec = doc.sections[0]
    sec.header.paragraphs[0].text = "Header: Department of Advanced Computing"
    sec.footer.paragraphs[0].text = "Footer: Confidential Page 1"

    doc.add_paragraph("Top Level Heading 1")

    # Table with nested table inside cell (0, 0)
    tbl = doc.add_table(rows=2, cols=2)
    c00 = tbl.cell(0, 0)
    c00.paragraphs[0].text = "Outer Cell 0,0 Text"

    # Add nested table inside c00
    nested_xml = parse_xml(
        f'<w:tbl {nsdecls("w")}>'
        f'  <w:tr><w:tc><w:p><w:r><w:t>Nested Cell Inner Text</w:t></w:r></w:p></w:tc></w:tr>'
        f'</w:tbl>'
    )
    c00._tc.append(nested_xml)

    tbl.cell(0, 1).paragraphs[0].text = "Outer Cell 0,1 Text"
    tbl.cell(1, 0).paragraphs[0].text = "Outer Cell 1,0 Text"
    tbl.cell(1, 1).paragraphs[0].text = "Outer Cell 1,1 Text"

    # Add paragraph with textbox
    p_tb = doc.add_paragraph("Paragraph with Textbox: ")
    txbx_xml = parse_xml(
        f'<w:drawing {nsdecls("w")}>'
        f'  <w:txbxContent>'
        f'    <w:p><w:r><w:t>Sidebar Callout Content inside Textbox</w:t></w:r></w:p>'
        f'  </w:txbxContent>'
        f'</w:drawing>'
    )
    p_tb._p.append(txbx_xml)

    test_file = tmp_path / "nested_and_txbx.docx"
    doc.save(str(test_file))

    extractor = DocumentExtractor(test_file)
    segments, diagnostics = extractor.extract_all()

    assert diagnostics.extraction_status == "SUCCESS"
    assert diagnostics.headers_count >= 1
    assert diagnostics.footers_count >= 1
    assert diagnostics.tables_count >= 1
    assert diagnostics.nested_tables_count >= 1
    assert diagnostics.textboxes_count >= 1

    seg_texts = [s.raw_text for s in segments]
    assert any("Header: Department of Advanced Computing" in t for t in seg_texts)
    assert any("Footer: Confidential Page 1" in t for t in seg_texts)
    assert any("Outer Cell 0,0 Text" in t for t in seg_texts)
    assert any("Nested Cell Inner Text" in t for t in seg_texts)
    assert any("Sidebar Callout Content inside Textbox" in t for t in seg_texts)

def test_dual_view_analysis_response():
    """Verify that AnalysisResponse provides both View A and View B with full coverage."""
    assert SAMPLE_PATH.exists()
    analysis = analyze_docx(SAMPLE_PATH, "dual_view_test", SAMPLE_PATH.name)

    # View A verification (Complete Extracted Content)
    assert analysis.extracted_segments is not None
    assert len(analysis.extracted_segments) >= 270
    assert all(hasattr(s, "segment_id") for s in analysis.extracted_segments)
    assert all(hasattr(s, "source_location") for s in analysis.extracted_segments)
    assert all(hasattr(s, "formatting") for s in analysis.extracted_segments)

    # View B verification (AI-Organised Fields + Unclassified Review)
    assert len(analysis.elements) >= 30
    elem_ids = {e.id for e in analysis.elements}
    assert "event_title" in elem_ids
    assert "resource_person_ref" in elem_ids
    assert "event_date" in elem_ids
    assert "num_days" in elem_ids
    assert "event_coordinator" in elem_ids
    assert "program_type" in elem_ids
    assert "annexure_ii_brochure" in elem_ids
    assert "annexure_iii_participants" in elem_ids
    assert "annexure_iv_photo_1" in elem_ids
    assert "annexure_v_feedback" in elem_ids
    assert "annexure_vi_drive_link" in elem_ids
    assert "annexure_vii_description" in elem_ids

    # Unclassified elements verification
    assert analysis.unclassified_elements is not None
    assert len(analysis.unclassified_elements) >= 15
    assert "UNCLASSIFIED_REVIEW" in analysis.categories
    for ue in analysis.unclassified_elements:
        assert ue.category == "UNCLASSIFIED_REVIEW"
        assert ue.source_segment_id is not None
        assert ue.source_location is not None

def test_source_mapped_modification_of_unclassified_element(tmp_path):
    """Verify that an unclassified narrative segment can be modified via source mapping."""
    doc = docx.Document()
    doc.add_paragraph("Event Details Section")
    doc.add_paragraph("Title of the Event: Innovation Bootcamp 2026")
    doc.add_paragraph("Event Date: 15.10.2026")
    doc.add_paragraph("Original unclassified background narrative text that must be updated.")

    test_file = tmp_path / "source_map_test.docx"
    doc.save(str(test_file))

    # Analyze document
    analysis = analyze_docx(test_file, "sm_test", test_file.name)
    assert len(analysis.unclassified_elements) >= 1

    target_ue = None
    for ue in analysis.unclassified_elements:
        if "Original unclassified background" in str(ue.current_value):
            target_ue = ue
            break
    assert target_ue is not None

    # Modify the unclassified element
    mod = ElementModification(
        element_id=target_ue.id,
        replacement_type="text",
        text_value="Updated narrative content verified via source-mapped paragraph modifier."
    )
    result = modify_docx(test_file, [mod], test_file.name)

    assert result.changes_count == 1
    assert result.validation.is_valid is True

    # Re-open modified document and verify text changed
    modified_path = PROCESSED_DIR / result.modified_filename
    assert modified_path.exists()
    mod_doc = docx.Document(str(modified_path))
    mod_texts = [p.text for p in mod_doc.paragraphs]
    assert any("Updated narrative content verified via source-mapped" in t for t in mod_texts)
    assert not any("Original unclassified background narrative" in t for t in mod_texts)

def test_unrecognised_narrative_paragraph_remains_available(tmp_path):
    """Prove that unrecognised narrative paragraphs remain 100% available in both views."""
    doc = docx.Document()
    doc.add_paragraph("Title of the Event: Edge AI Summit")
    doc.add_paragraph("Event Date: 20.11.2026")
    doc.add_paragraph("This symposium was founded in 2018 to explore embedded machine learning.")
    doc.add_paragraph("Over forty senior researchers presented benchmarks on microprocessor accelerators.")
    doc.add_paragraph("Collaborative grant applications will be prepared for the upcoming fiscal quarter.")

    test_file = tmp_path / "narrative_retention.docx"
    doc.save(str(test_file))

    analysis = analyze_docx(test_file, "narrative_test", test_file.name)

    # View A verification (All 5 paragraphs in extracted_segments)
    seg_texts = [s.raw_text for s in analysis.extracted_segments if not s.is_empty]
    assert any("founded in 2018 to explore" in t for t in seg_texts)
    assert any("Over forty senior researchers" in t for t in seg_texts)
    assert any("Collaborative grant applications" in t for t in seg_texts)

    # View B verification (All 3 narrative paragraphs in unclassified_elements)
    ue_values = [str(ue.current_value) for ue in analysis.unclassified_elements]
    assert any("founded in 2018 to explore" in v for v in ue_values)
    assert any("Over forty senior researchers" in v for v in ue_values)
    assert any("Collaborative grant applications" in v for v in ue_values)

def test_mixed_bold_regular_runs_and_tabs_preserved(tmp_path):
    """Verify that mixed formatting, explicit tabs, and Unicode are faithfully preserved."""
    doc = docx.Document()
    p = doc.add_paragraph()
    r0 = p.add_run("Label: ")
    r0.bold = True
    r1 = p.add_run("\t\t")
    r2 = p.add_run("Regular Italic Value")
    r2.italic = True
    r3 = p.add_run("\n")
    r4 = p.add_run("Multilingual: Chennai / சென்னை / 日本語 / Café & Résumé")

    test_file = tmp_path / "formatting_preservation.docx"
    doc.save(str(test_file))

    extractor = DocumentExtractor(test_file)
    segments, diagnostics = extractor.extract_all()

    assert len(segments) >= 1
    seg = next(s for s in segments if "Multilingual" in s.raw_text)
    # Verify raw text preserves tabs, line break, and Unicode exactly
    assert "\t\t" in seg.raw_text
    assert "\n" in seg.raw_text
    assert "சென்னை" in seg.raw_text
    assert "日本語" in seg.raw_text
    assert "Café & Résumé" in seg.raw_text

    # Verify run metadata
    assert len(seg.runs) >= 4
    assert seg.runs[0]["is_bold"] is True
    assert seg.runs[2]["is_italic"] is True

def test_numbered_and_bulleted_list_metadata(tmp_path):
    """Verify that list numbering metadata (w:ilvl and w:numId) is captured in formatting."""
    doc = docx.Document()
    p = doc.add_paragraph("Item 1.1: Core System Requirement")
    num_xml = parse_xml(
        f'<w:numPr {nsdecls("w")}>'
        f'  <w:ilvl w:val="2"/>'
        f'  <w:numId w:val="7"/>'
        f'</w:numPr>'
    )
    p._p.get_or_add_pPr().append(num_xml)

    test_file = tmp_path / "numbered_list.docx"
    doc.save(str(test_file))

    extractor = DocumentExtractor(test_file)
    segments, diagnostics = extractor.extract_all()

    assert len(segments) >= 1
    seg = next(s for s in segments if "Core System Requirement" in s.raw_text)
    assert seg.formatting.list_level == 2
    assert seg.formatting.list_num_id == 7

def test_header_and_footer_tables_extraction(tmp_path):
    """Verify that tables inside headers and footers are extracted and reported."""
    doc = docx.Document()
    sec = doc.sections[0]
    
    # Table inside Header
    hdr_tbl = sec.header.add_table(rows=1, cols=2, width=docx.shared.Inches(6))
    hdr_tbl.cell(0, 0).paragraphs[0].text = "Header Left Cell"
    hdr_tbl.cell(0, 1).paragraphs[0].text = "Header Right Cell"

    # Table inside Footer
    ftr_tbl = sec.footer.add_table(rows=1, cols=2, width=docx.shared.Inches(6))
    ftr_tbl.cell(0, 0).paragraphs[0].text = "Footer Left Cell"
    ftr_tbl.cell(0, 1).paragraphs[0].text = "Footer Right Cell"

    doc.add_paragraph("Document body text")

    test_file = tmp_path / "header_footer_tables.docx"
    doc.save(str(test_file))

    extractor = DocumentExtractor(test_file)
    segments, diagnostics = extractor.extract_all()

    seg_texts = [s.raw_text for s in segments]
    assert any("Header Left Cell" in t for t in seg_texts)
    assert any("Header Right Cell" in t for t in seg_texts)
    assert any("Footer Left Cell" in t for t in seg_texts)
    assert any("Footer Right Cell" in t for t in seg_texts)
    assert diagnostics.headers_count >= 1
    assert diagnostics.footers_count >= 1

def test_repeated_text_in_different_locations_preserved(tmp_path):
    """Verify that identical text in multiple locations produces distinct segments without loss."""
    doc = docx.Document()
    disclaimer = "CONFIDENTIAL: Internal institutional evaluation only."
    doc.add_paragraph(disclaimer)

    tbl = doc.add_table(rows=1, cols=1)
    tbl.cell(0, 0).paragraphs[0].text = disclaimer

    doc.add_paragraph("Middle narrative block")
    doc.add_paragraph(disclaimer)

    test_file = tmp_path / "repeated_text.docx"
    doc.save(str(test_file))

    extractor = DocumentExtractor(test_file)
    segments, diagnostics = extractor.extract_all()

    matching = [s for s in segments if disclaimer in s.raw_text]
    assert len(matching) == 3
    # Verify all 3 have distinct segment IDs
    matching_ids = {s.segment_id for s in matching}
    assert len(matching_ids) == 3

def test_unsupported_content_produces_visible_diagnostic(tmp_path):
    """Verify that unsupported elements produce transparent diagnostics without silent loss."""
    doc = docx.Document()
    doc.add_paragraph("Standard narrative paragraph")

    # Add OMath element
    math_p = doc.add_paragraph()
    math_xml = parse_xml(
        f'<m:oMath {nsdecls("m")}>'
        f'  <m:r><m:t>E = mc^2</m:t></m:r>'
        f'</m:oMath>'
    )
    math_p._p.append(math_xml)

    # Add tracked deletion element
    del_p = doc.add_paragraph()
    del_xml = parse_xml(
        f'<w:del {nsdecls("w")}>'
        f'  <w:r><w:delText>Obsolete historical clause</w:delText></w:r>'
        f'</w:del>'
    )
    del_p._p.append(del_xml)

    test_file = tmp_path / "unsupported_elements.docx"
    doc.save(str(test_file))

    extractor = DocumentExtractor(test_file)
    manifest = extractor.extract_manifest()

    assert manifest.diagnostics.extraction_status == "SUCCESS"
    unsupported_types = [u["type"] for u in manifest.diagnostics.unsupported_elements]
    assert any("OMath" in t for t in unsupported_types)
    assert any("Tracked Deletions" in t for t in unsupported_types)

def test_extraction_and_classification_independence(tmp_path):
    """Verify that extraction is strictly decoupled from semantic event classification."""
    doc = docx.Document()
    doc.add_paragraph("Random Title: Physics Laboratory Experiment 4")
    doc.add_paragraph("Date: 12.04.2026")
    doc.add_paragraph("Measurement data collected across three trials.")

    test_file = tmp_path / "decoupled_test.docx"
    doc.save(str(test_file))

    # Extractor runs completely independently of any classifier
    extractor = DocumentExtractor(test_file)
    segments, diagnostics = extractor.extract_all()
    assert len(segments) >= 3

    # Engine consumes extracted segments cleanly
    engine = AIUnderstandingEngine()
    result = engine.interpret(segments, diagnostics, {}, {}, {})
    assert result.document_category in ("ACADEMIC_COURSEWORK", "GENERIC_DOCUMENT")
    assert "event_coordinator" not in [e.id for e in result.classified_elements]

