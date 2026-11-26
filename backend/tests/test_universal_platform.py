import io
import pytest
from pathlib import Path
from PIL import Image
import docx
from docx.oxml import parse_xml
from docx.oxml.ns import nsdecls

from backend.services.universal.session_manager import UniversalSessionManager
from backend.services.universal.modifier import UniversalDocumentModifier
from backend.services.universal.ai_interpreter import UniversalAIInterpreter
from backend.models.universal_schemas import (
    OperationPlan,
    UniversalOperation,
    ExecutePlanRequest,
    UniversalCommandRequest,
)

def _create_synthetic_docx_bytes() -> bytes:
    """
    Creates a rich, completely synthetic DOCX document for testing all 10 scenarios.
    Strictly isolated and synthetic; never touches or inspects any external sample file.
    """
    doc = docx.Document()
    
    # Heading & Intro
    doc.add_heading("Annual Institutional Performance and Research Summary", level=0)
    p_intro = doc.add_paragraph("The primary administrative hub is in Chennai.")
    
    # Add a synthetic hyperlink into p_intro
    part = doc.part
    r_id = part.relate_to("https://saveetha.ac.in", docx.opc.constants.RELATIONSHIP_TYPE.HYPERLINK, is_external=True)
    hyperlink_xml = parse_xml(
        f'<w:hyperlink {nsdecls("w", "r")} r:id="{r_id}">'
        f'<w:r><w:rPr><w:color w:val="0000FF"/><w:u w:val="single"/></w:rPr>'
        f'<w:t>Official University Portal</w:t></w:r>'
        f'</w:hyperlink>'
    )
    p_intro._p.append(hyperlink_xml)

    # First Image (Red Square)
    img_buf1 = io.BytesIO()
    img1 = Image.new("RGB", (120, 120), color=(220, 40, 40))
    img1.save(img_buf1, format="PNG")
    img_buf1.seek(0)
    doc.add_picture(img_buf1, width=docx.shared.Inches(1.5))
    doc.add_paragraph("Figure 1: Campus Administrative Center")

    # Table 1: Staff Directory
    doc.add_heading("2. Participant & Staff Directory", level=1)
    tbl1 = doc.add_table(rows=1, cols=4)
    tbl1.style = "Table Grid"
    hdr_cells = tbl1.rows[0].cells
    hdr_cells[0].text = "Name"
    hdr_cells[1].text = "Register Number"
    hdr_cells[2].text = "Place"
    hdr_cells[3].text = "Department"

    data1 = [
        ["Arun Kumar", "211419104001", "Chennai", "ECE"],
        ["Priya S", "211419104002", "Madurai", "CSE"],
        ["Karthik R", "211419104003", "Chennai", "MECH"],
        ["Deepa M", "211419104004", "Coimbatore", "ECE"],
        ["Arun Kumar", "211419104001", "Chennai", "ECE"],  # Duplicate
        ["Suresh V", "211419104005", "Salem", "CIVIL"],
    ]
    for row in data1:
        r_cells = tbl1.add_row().cells
        for idx, val in enumerate(row):
            r_cells[idx].text = val

    # Second Image (Blue Square)
    img_buf2 = io.BytesIO()
    img2 = Image.new("RGB", (120, 120), color=(40, 80, 220))
    img2.save(img_buf2, format="PNG")
    img_buf2.seek(0)
    doc.add_picture(img_buf2, width=docx.shared.Inches(1.5))
    doc.add_paragraph("Figure 2: Robotics Testing Lab")

    # Table 2: Project Approvals
    doc.add_heading("3. Project Approvals", level=1)
    tbl2 = doc.add_table(rows=1, cols=4)
    tbl2.style = "Table Grid"
    hdr_cells2 = tbl2.rows[0].cells
    hdr_cells2[0].text = "Project ID"
    hdr_cells2[1].text = "Title"
    hdr_cells2[2].text = "Budget"
    hdr_cells2[3].text = "Place"

    data2 = [
        ["PRJ-01", "Autonomous Drone", "50000", "Chennai"],
        ["PRJ-02", "Smart Grid", "75000", "Bangalore"],
    ]
    for row in data2:
        r_cells = tbl2.add_row().cells
        for idx, val in enumerate(row):
            r_cells[idx].text = val

    doc.add_paragraph("Concluding session: A special symposium held in Chennai.")

    out_buf = io.BytesIO()
    doc.save(out_buf)
    return out_buf.getvalue()


# ==============================================================================
# SCENARIO 1: CONDITIONAL ROW DELETION
# ==============================================================================
def test_scenario_1_conditional_row_deletion():
    raw_bytes = _create_synthetic_docx_bytes()
    sess_id, model = UniversalSessionManager.create_session(raw_bytes, "synthetic_test_1.docx")
    
    # Table 1 has 6 data rows: 3 with Chennai, 1 Madurai, 1 Coimbatore, 1 Salem
    t1 = model.tables[0]
    assert len(t1.rows) == 6

    # Execute conditional deletion: Delete all rows where Place is Chennai
    plan = UniversalAIInterpreter.interpret_command(
        command="Remove all table rows where Place is Chennai",
        model=model,
        doc_path=UniversalSessionManager.get_current_path(sess_id),
        target_table_id=t1.table_id,
    )
    assert plan.affected_counts.get("rows_affected") == 3

    # Execute plan
    modifier = UniversalDocumentModifier(UniversalSessionManager.get_current_path(sess_id))
    new_bytes, counts = modifier.execute_plan(plan)
    updated_model = UniversalSessionManager.commit_version(sess_id, new_bytes, "Delete Chennai rows", counts)

    # Verify: exactly 3 rows remain in Table 1; header intact
    t1_updated = updated_model.tables[0]
    assert t1_updated.headers == ["Name", "Register Number", "Place", "Department"]
    assert len(t1_updated.rows) == 3
    remaining_places = [r[2] for r in t1_updated.rows]
    assert "Chennai" not in remaining_places
    assert remaining_places == ["Madurai", "Coimbatore", "Salem"]

    # Table 2 must be 100% untouched
    t2 = updated_model.tables[1]
    assert len(t2.rows) == 2


# ==============================================================================
# SCENARIO 2: CONDITIONAL BULK REPLACEMENT IN SPECIFIC COLUMN ONLY
# ==============================================================================
def test_scenario_2_conditional_bulk_replacement_column_only():
    raw_bytes = _create_synthetic_docx_bytes()
    sess_id, model = UniversalSessionManager.create_session(raw_bytes, "synthetic_test_2.docx")
    t1 = model.tables[0]

    plan = UniversalAIInterpreter.interpret_command(
        command="Replace Chennai with Madurai in Place column",
        model=model,
        doc_path=UniversalSessionManager.get_current_path(sess_id),
        target_table_id=t1.table_id,
    )
    modifier = UniversalDocumentModifier(UniversalSessionManager.get_current_path(sess_id))
    new_bytes, counts = modifier.execute_plan(plan)
    updated_model = UniversalSessionManager.commit_version(sess_id, new_bytes, "Replace in Place col", counts)

    # In Table 1, Place column must have Madurai instead of Chennai
    t1_updated = updated_model.tables[0]
    places = [r[2] for r in t1_updated.rows]
    assert "Chennai" not in places
    assert places.count("Madurai") == 4  # 1 original + 3 replaced

    # Check paragraph outside table: Chennai must NOT have been changed!
    curr_doc = docx.Document(UniversalSessionManager.get_current_path(sess_id))
    p0_text = curr_doc.paragraphs[1].text
    assert "Chennai" in p0_text

    # Table 2 must NOT have been changed!
    t2_updated = updated_model.tables[1]
    assert t2_updated.rows[0][3] == "Chennai"


# ==============================================================================
# SCENARIO 3: WHOLE-DOCUMENT REPLACEMENT
# ==============================================================================
def test_scenario_3_whole_document_replacement():
    raw_bytes = _create_synthetic_docx_bytes()
    sess_id, model = UniversalSessionManager.create_session(raw_bytes, "synthetic_test_3.docx")

    plan = UniversalAIInterpreter.interpret_command(
        command="Replace Chennai with Madurai everywhere in this document",
        model=model,
        doc_path=UniversalSessionManager.get_current_path(sess_id),
    )
    modifier = UniversalDocumentModifier(UniversalSessionManager.get_current_path(sess_id))
    new_bytes, counts = modifier.execute_plan(plan)
    updated_model = UniversalSessionManager.commit_version(sess_id, new_bytes, "Replace everywhere", counts)

    # Verify Chennai is zero across paragraphs and tables
    curr_doc = docx.Document(UniversalSessionManager.get_current_path(sess_id))
    for p in curr_doc.paragraphs:
        assert "Chennai" not in p.text

    for tbl in curr_doc.tables:
        for row in tbl.rows:
            for cell in row.cells:
                assert "Chennai" not in cell.text


# ==============================================================================
# SCENARIO 4: DUPLICATE DETECTION AND REMOVAL
# ==============================================================================
def test_scenario_4_duplicate_detection_and_removal():
    raw_bytes = _create_synthetic_docx_bytes()
    sess_id, model = UniversalSessionManager.create_session(raw_bytes, "synthetic_test_4.docx")
    t1 = model.tables[0]
    assert len(t1.rows) == 6  # includes 1 duplicate of Arun Kumar (211419104001)

    plan = UniversalAIInterpreter.interpret_command(
        command="Remove duplicate records based on Register Number",
        model=model,
        doc_path=UniversalSessionManager.get_current_path(sess_id),
        target_table_id=t1.table_id,
    )
    assert plan.affected_counts.get("rows_affected") == 1
    assert len(plan.preview_items) == 1
    assert "Arun Kumar" in plan.preview_items[0].before

    # Execute
    modifier = UniversalDocumentModifier(UniversalSessionManager.get_current_path(sess_id))
    new_bytes, counts = modifier.execute_plan(plan)
    updated_model = UniversalSessionManager.commit_version(sess_id, new_bytes, "Deduplicate", counts)

    # Verify: 5 rows remain, all distinct register numbers
    t1_updated = updated_model.tables[0]
    assert len(t1_updated.rows) == 5
    reg_nums = [r[1] for r in t1_updated.rows]
    assert len(reg_nums) == len(set(reg_nums))


# ==============================================================================
# SCENARIO 5: IMAGE REPLACEMENT ISOLATION
# ==============================================================================
def test_scenario_5_image_replacement_isolation():
    raw_bytes = _create_synthetic_docx_bytes()
    sess_id, model = UniversalSessionManager.create_session(raw_bytes, "synthetic_test_5.docx")
    assert len(model.images) == 2

    # Target the first image
    img0 = model.images[0]
    img1 = model.images[1]

    # Generate a new green image
    new_img_buf = io.BytesIO()
    green_img = Image.new("RGB", (150, 150), color=(0, 200, 0))
    green_img.save(new_img_buf, format="PNG")
    new_img_bytes = new_img_buf.getvalue()

    from backend.core.config import PROCESSED_DIR
    new_img_id = "test_green_img.png"
    (PROCESSED_DIR / new_img_id).write_bytes(new_img_bytes)

    plan = OperationPlan(
        plan_id="plan_img_rep",
        session_id=sess_id,
        operations=[
            UniversalOperation(
                op_id="op_rep_img",
                op_type="image_replace",
                description="Replace Image 0 with green image",
                parameters={
                    "image_id": img0.image_id,
                    "r_id": img0.r_id,
                    "new_image_file_id": new_img_id,
                },
            )
        ],
    )

    modifier = UniversalDocumentModifier(UniversalSessionManager.get_current_path(sess_id))
    new_bytes, counts = modifier.execute_plan(plan)
    updated_model = UniversalSessionManager.commit_version(sess_id, new_bytes, "Replace image 0", counts)

    # Verify: image count is still 2
    assert len(updated_model.images) == 2
    # Verify image 1 was untouched (still 120x120 blue)
    curr_doc = docx.Document(UniversalSessionManager.get_current_path(sess_id))
    img1_part = curr_doc.part.rels[img1.r_id].target_part
    im1_read = Image.open(io.BytesIO(img1_part.blob))
    assert im1_read.width == 120
    assert im1_read.height == 120


# ==============================================================================
# SCENARIO 6: HYPERLINK EDITING (URL & TEXT SEPARATION)
# ==============================================================================
def test_scenario_6_hyperlink_editing():
    raw_bytes = _create_synthetic_docx_bytes()
    sess_id, model = UniversalSessionManager.create_session(raw_bytes, "synthetic_test_6.docx")
    assert len(model.links) >= 1
    l0 = model.links[0]
    assert l0.url == "https://saveetha.ac.in"
    assert "Official University Portal" in l0.text

    # 1. Update URL only, keep text
    plan_url = UniversalAIInterpreter.interpret_command(
        command="Change the hyperlink destination to https://engineering.saveetha.com",
        model=model,
        doc_path=UniversalSessionManager.get_current_path(sess_id),
    )
    modifier = UniversalDocumentModifier(UniversalSessionManager.get_current_path(sess_id))
    new_bytes, counts = modifier.execute_plan(plan_url)
    model_v1 = UniversalSessionManager.commit_version(sess_id, new_bytes, "Update URL", counts)

    assert model_v1.links[0].url == "https://engineering.saveetha.com"
    assert "Official University Portal" in model_v1.links[0].text

    # 2. Update text only, keep URL
    plan_txt = UniversalAIInterpreter.interpret_command(
        command="Change the hyperlink display text to 'Explore Our Campus'",
        model=model_v1,
        doc_path=UniversalSessionManager.get_current_path(sess_id),
    )
    modifier_v1 = UniversalDocumentModifier(UniversalSessionManager.get_current_path(sess_id))
    new_bytes2, counts2 = modifier_v1.execute_plan(plan_txt)
    model_v2 = UniversalSessionManager.commit_version(sess_id, new_bytes2, "Update text", counts2)

    assert model_v2.links[0].url == "https://engineering.saveetha.com"
    assert model_v2.links[0].text == "Explore Our Campus"


# ==============================================================================
# SCENARIO 7: MIXED MULTI-OPERATION BATCH
# ==============================================================================
def test_scenario_7_mixed_operations_batch():
    raw_bytes = _create_synthetic_docx_bytes()
    sess_id, model = UniversalSessionManager.create_session(raw_bytes, "synthetic_test_7.docx")

    # Batch:
    # 1. Table row deletion
    # 2. Replace text in paragraph
    t1 = model.tables[0]
    plan = OperationPlan(
        plan_id="plan_mixed",
        session_id=sess_id,
        operations=[
            UniversalOperation(
                op_id="op_del_row",
                op_type="table_delete_rows",
                description="Delete Chennai rows in Table 1",
                parameters={
                    "table_index": 0,
                    "condition": {"column": "Place", "operator": "equals", "value": "Chennai"},
                },
            ),
            UniversalOperation(
                op_id="op_edit_p",
                op_type="text_edit_paragraph",
                description="Update intro paragraph",
                parameters={
                    "element_id": "p_1",
                    "new_text": "The updated administrative center is situated in New Delhi.",
                },
            ),
        ],
    )
    modifier = UniversalDocumentModifier(UniversalSessionManager.get_current_path(sess_id))
    new_bytes, counts = modifier.execute_plan(plan)
    updated_model = UniversalSessionManager.commit_version(sess_id, new_bytes, "Mixed batch", counts)

    # Check both changes succeeded
    assert len(updated_model.tables[0].rows) == 3
    curr_doc = docx.Document(UniversalSessionManager.get_current_path(sess_id))
    assert "New Delhi" in curr_doc.paragraphs[1].text


# ==============================================================================
# SCENARIO 8: UNDO AND REDO
# ==============================================================================
def test_scenario_8_undo_and_redo():
    raw_bytes = _create_synthetic_docx_bytes()
    sess_id, model_v0 = UniversalSessionManager.create_session(raw_bytes, "synthetic_test_8.docx")
    assert model_v0.version == 0
    assert not model_v0.can_undo

    # Apply change (delete 3 rows)
    plan = UniversalAIInterpreter.interpret_command(
        command="Remove all table rows where Place is Chennai",
        model=model_v0,
        doc_path=UniversalSessionManager.get_current_path(sess_id),
    )
    modifier = UniversalDocumentModifier(UniversalSessionManager.get_current_path(sess_id))
    new_bytes, counts = modifier.execute_plan(plan)
    model_v1 = UniversalSessionManager.commit_version(sess_id, new_bytes, "Op 1", counts)
    assert model_v1.version == 1
    assert model_v1.can_undo
    assert len(model_v1.tables[0].rows) == 3

    # Undo
    model_undo = UniversalSessionManager.undo(sess_id)
    assert model_undo.version == 0
    assert not model_undo.can_undo
    assert model_undo.can_redo
    assert len(model_undo.tables[0].rows) == 6  # Full 6 rows restored!

    # Redo
    model_redo = UniversalSessionManager.redo(sess_id)
    assert model_redo.version == 1
    assert model_redo.can_undo
    assert not model_redo.can_redo
    assert len(model_redo.tables[0].rows) == 3  # Back to 3 rows!


# ==============================================================================
# SCENARIO 9: SESSION ISOLATION
# ==============================================================================
def test_scenario_9_session_isolation():
    raw1 = _create_synthetic_docx_bytes()
    sess1, model1 = UniversalSessionManager.create_session(raw1, "doc_alpha.docx")

    # Create second distinct document
    doc2 = docx.Document()
    doc2.add_heading("Beta Document", level=0)
    doc2.add_paragraph("Unique content for Beta.")
    buf2 = io.BytesIO()
    doc2.save(buf2)
    raw2 = buf2.getvalue()

    sess2, model2 = UniversalSessionManager.create_session(raw2, "doc_beta.docx")

    assert sess1 != sess2
    assert model1.summary["total_tables"] == 2
    assert model2.summary["total_tables"] == 0

    # Modify sess1
    plan1 = UniversalAIInterpreter.interpret_command(
        command="Replace Chennai with Madurai everywhere in this document",
        model=model1,
        doc_path=UniversalSessionManager.get_current_path(sess1),
    )
    modifier1 = UniversalDocumentModifier(UniversalSessionManager.get_current_path(sess1))
    new_bytes1, counts1 = modifier1.execute_plan(plan1)
    UniversalSessionManager.commit_version(sess1, new_bytes1, "Replace in sess1", counts1)

    # Check sess2 was completely unperturbed
    model2_check = UniversalSessionManager.get_model(sess2)
    assert model2_check.version == 0
    assert model2_check.summary["total_tables"] == 0
    curr2 = docx.Document(UniversalSessionManager.get_current_path(sess2))
    assert curr2.paragraphs[1].text == "Unique content for Beta."


# ==============================================================================
# SCENARIO 10: SAFE FAILURE AND CORRUPT INPUT PROTECTION
# ==============================================================================
def test_scenario_10_safe_failure_protection():
    raw_bytes = _create_synthetic_docx_bytes()
    sess_id, model = UniversalSessionManager.create_session(raw_bytes, "synthetic_test_10.docx")

    # 1. Invalid operation (targeting non-existent table index 99)
    plan_invalid = OperationPlan(
        plan_id="plan_bad",
        session_id=sess_id,
        operations=[
            UniversalOperation(
                op_id="bad_op",
                op_type="table_delete_rows",
                description="Delete invalid table",
                parameters={"table_index": 99, "row_indices": [1]},
            )
        ],
    )
    modifier = UniversalDocumentModifier(UniversalSessionManager.get_current_path(sess_id))
    new_bytes, counts = modifier.execute_plan(plan_invalid)
    assert counts["rows_affected"] == 0

    # Document must still reopen with 100% integrity
    doc_after = docx.Document(io.BytesIO(new_bytes))
    assert len(doc_after.tables) == 2
    assert len(doc_after.paragraphs) > 0
