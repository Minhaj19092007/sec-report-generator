from pathlib import Path
from docx import Document
from backend.services.document_workspace.observer import analyse_document

def test_docx_text_and_table_are_observed(tmp_path):
    doc = Document()
    doc.add_heading("Project Overview", level=1)
    doc.add_paragraph("A synthetic paragraph for isolated testing.")
    table = doc.add_table(rows=2, cols=2)
    table.cell(0, 0).text = "Name"
    table.cell(0, 1).text = "Value"
    table.cell(1, 0).text = "Alpha"
    table.cell(1, 1).text = "42"
    source = tmp_path / "fixture.docx"
    doc.save(source)
    result = analyse_document(source, tmp_path, source.name)
    assert result["format"] == "docx"
    assert any(e["kind"] == "heading" and e["text"] == "Project Overview" for e in result["elements"])
    assert any(e["kind"] == "table" and e["rows"][1][1] == "42" for e in result["elements"])

def test_docx_empty_document(tmp_path):
    source = tmp_path / "empty.docx"
    Document().save(source)
    result = analyse_document(source, tmp_path, source.name)
    assert result["element_count"] == 0
    assert result["image_count"] == 0
