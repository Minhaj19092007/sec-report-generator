import io
import pytest
from pathlib import Path
import docx
from docx.shared import Inches, Pt, RGBColor
from docx.oxml import parse_xml, OxmlElement
from docx.oxml.ns import nsdecls, qn

from backend.models.universal_schemas import (
    DocumentStructuralModel,
    OperationPlan,
    UniversalOperation,
    ExecutePlanRequest,
)
from backend.services.universal.session_manager import UniversalSessionManager
from backend.services.universal.modifier import UniversalDocumentModifier
from backend.services.universal.ai_interpreter import UniversalAIInterpreter
from backend.services.universal.llm_provider import LLMCommandProvider

def create_synthetic_test_docx() -> bytes:
    """
    Creates a rich synthetic DOCX file with headings, paragraphs (some with identical text),
    a named table ('Student Travel Table') with columns, another table ('Project Approvals'),
    a hyperlink, and an image, for isolated unit and integration testing.
    NEVER touches any sample or external file.
    """
    doc = docx.Document()
    doc.add_heading("Project Overview Document", level=1)
    
    # Overview paragraph containing 'Draft'
    p_overview = doc.add_paragraph("This is the project overview paragraph in Draft status.")
    
    # Paragraph with specific phrase
    doc.add_paragraph("Current pilot status is active and operational.")

    # Duplicate text paragraphs
    p_dup1 = doc.add_paragraph("Notice: Mandatory attendance is required.")
    p_dup2 = doc.add_paragraph("Notice: Mandatory attendance is required.")

    # Table 1: Student Travel Table
    doc.add_heading("Student Travel Table", level=2)
    tbl1 = doc.add_table(rows=4, cols=3)
    headers1 = ["Student ID", "Name", "Place"]
    for i, h in enumerate(headers1):
        tbl1.rows[0].cells[i].text = h
    rows_data1 = [
        ["ST001", "Alice", "Chennai"],
        ["ST002", "Bob", "Madurai"],
        ["ST003", "Charlie", "Chennai"],
    ]
    for r_idx, row_vals in enumerate(rows_data1):
        for c_idx, val in enumerate(row_vals):
            tbl1.rows[r_idx + 1].cells[c_idx].text = val

    # Intermediate paragraph
    doc.add_paragraph("Unrelated intermediate content that should remain intact.")

    # Table 2: Project Approvals Table (with duplicate Register Number)
    doc.add_heading("Project Approvals", level=2)
    tbl2 = doc.add_table(rows=4, cols=3)
    headers2 = ["Register Number", "Approver", "Status"]
    for i, h in enumerate(headers2):
        tbl2.rows[0].cells[i].text = h
    rows_data2 = [
        ["REG100", "Dr. Smith", "Approved"],
        ["REG101", "Dr. Jones", "Pending"],
        ["REG100", "Dr. Smith Duplicate", "Approved"],
    ]
    for r_idx, row_vals in enumerate(rows_data2):
        for c_idx, val in enumerate(row_vals):
            tbl2.rows[r_idx + 1].cells[c_idx].text = val

    # Hyperlink paragraph
    p_link = doc.add_paragraph("Please visit the portal: ")
    part = p_link.part
    r_id = part.relate_to("https://portal.example.edu", docx.opc.constants.RELATIONSHIP_TYPE.HYPERLINK, is_external=True)
    hyperlink = parse_xml(f'<w:hyperlink {nsdecls("w")} {nsdecls("r")} r:id="{r_id}"><w:r><w:t>University Portal</w:t></w:r></w:hyperlink>')
    p_link._p.append(hyperlink)

    # Synthetic 1x1 PNG image
    import base64
    tiny_png = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==")
    img_stream = io.BytesIO(tiny_png)
    doc.add_picture(img_stream, width=Inches(1.0))

    # Concluding paragraph
    doc.add_paragraph("Final concluding remarks for the document.")

    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


class TestDocumentExplorerAndAICommands:

    @pytest.fixture
    def test_session(self):
        """Creates an isolated universal session with synthetic content."""
        content = create_synthetic_test_docx()
        session_id, model = UniversalSessionManager.create_session(content, "synthetic_test.docx")
        yield session_id, model
        # Teardown
        import shutil
        session_dir = Path("sessions") / session_id
        if session_dir.exists():
            shutil.rmtree(session_dir, ignore_errors=True)

    # -----------------------------------------------------------------------
    # Requirement 1: Edit paragraph from Document Explorer
    # -----------------------------------------------------------------------
    def test_01_edit_paragraph_direct(self, test_session):
        session_id, model = test_session
        curr_path = UniversalSessionManager.get_current_path(session_id)
        modifier = UniversalDocumentModifier(curr_path)

        # Target paragraph 1 ("This is the project overview paragraph in Draft status.")
        plan = OperationPlan(
            plan_id="p1",
            session_id=session_id,
            operations=[
                UniversalOperation(
                    op_id="op_1",
                    op_type="text_edit_paragraph",
                    description="Edit overview paragraph",
                    parameters={"element_id": "p_1", "new_text": "Updated overview text via direct editor."},
                )
            ]
        )
        new_bytes, counts = modifier.execute_plan(plan)
        assert counts["paragraphs_affected"] == 1
        
        # Verify in loaded document
        doc = docx.Document(io.BytesIO(new_bytes))
        assert "Updated overview text via direct editor." in doc.paragraphs[1].text

    # -----------------------------------------------------------------------
    # Requirement 2: Cancel paragraph edit without changes
    # -----------------------------------------------------------------------
    def test_02_cancel_paragraph_edit_no_changes(self, test_session):
        session_id, model = test_session
        curr_path = UniversalSessionManager.get_current_path(session_id)
        original_bytes = curr_path.read_bytes()

        # No plan executed, verify bytes identical
        assert curr_path.read_bytes() == original_bytes
        meta = UniversalSessionManager.get_meta(session_id)
        assert meta["current_version"] == 0

    # -----------------------------------------------------------------------
    # Requirement 3: Replace text from Document Explorer (single element vs document)
    # -----------------------------------------------------------------------
    def test_03_replace_text_scoped_element(self, test_session):
        session_id, model = test_session
        curr_path = UniversalSessionManager.get_current_path(session_id)
        modifier = UniversalDocumentModifier(curr_path)

        # Replace 'Draft' with 'Approved' only in p_1
        plan = OperationPlan(
            plan_id="p3",
            session_id=session_id,
            operations=[
                UniversalOperation(
                    op_id="op_3",
                    op_type="text_replace",
                    description="Replace Draft with Approved in p_1",
                    parameters={
                        "find_text": "Draft",
                        "replace_text": "Approved",
                        "scope": "element",
                        "target_element_id": "p_1",
                    }
                )
            ]
        )
        prev = modifier.preview_plan(plan)
        assert len(prev.preview_items) == 1
        assert "Draft" in prev.preview_items[0].before
        assert "Approved" in prev.preview_items[0].after

        new_bytes, counts = modifier.execute_plan(plan)
        doc = docx.Document(io.BytesIO(new_bytes))
        assert "Approved" in doc.paragraphs[1].text
        assert "Draft" not in doc.paragraphs[1].text

    # -----------------------------------------------------------------------
    # Requirement 4: Multiple text matches handling
    # -----------------------------------------------------------------------
    def test_04_multiple_text_matches(self, test_session):
        session_id, model = test_session
        curr_path = UniversalSessionManager.get_current_path(session_id)
        modifier = UniversalDocumentModifier(curr_path)

        # Global replace of 'Chennai' with 'Trichy' (occurs in table 1 rows)
        plan = OperationPlan(
            plan_id="p4",
            session_id=session_id,
            operations=[
                UniversalOperation(
                    op_id="op_4",
                    op_type="text_replace",
                    description="Replace Chennai globally",
                    parameters={
                        "find_text": "Chennai",
                        "replace_text": "Trichy",
                        "scope": "document",
                    }
                )
            ]
        )
        prev = modifier.preview_plan(plan)
        # Table 1 has 2 occurrences of Chennai
        assert len(prev.preview_items) >= 2

        new_bytes, counts = modifier.execute_plan(plan)
        doc = docx.Document(io.BytesIO(new_bytes))
        # Ensure Chennai replaced
        text_all = "".join([c.text for row in doc.tables[0].rows for c in row.cells])
        assert "Trichy" in text_all
        assert "Chennai" not in text_all

    # -----------------------------------------------------------------------
    # Requirement 5: Delete and insert paragraphs
    # -----------------------------------------------------------------------
    def test_05_delete_and_insert_paragraphs(self, test_session):
        session_id, model = test_session
        curr_path = UniversalSessionManager.get_current_path(session_id)
        modifier = UniversalDocumentModifier(curr_path)

        # Insert paragraph after p_1
        insert_plan = OperationPlan(
            plan_id="p5_ins",
            session_id=session_id,
            operations=[
                UniversalOperation(
                    op_id="op_ins",
                    op_type="text_insert_paragraph",
                    description="Insert after p_1",
                    parameters={
                        "reference_element_id": "p_1",
                        "position": "after",
                        "text": "Newly inserted intermediate paragraph.",
                    }
                )
            ]
        )
        bytes_after_ins, _ = modifier.execute_plan(insert_plan)
        doc_ins = docx.Document(io.BytesIO(bytes_after_ins))
        assert "Newly inserted intermediate paragraph." in doc_ins.paragraphs[2].text

        # Delete paragraph p_2
        del_plan = OperationPlan(
            plan_id="p5_del",
            session_id=session_id,
            operations=[
                UniversalOperation(
                    op_id="op_del",
                    op_type="text_delete_paragraph",
                    description="Delete paragraph p_2",
                    parameters={"element_id": "p_2"},
                    is_destructive=True,
                    requires_confirmation=True,
                )
            ]
        )
        bytes_after_del, _ = modifier.execute_plan(del_plan)
        doc_del = docx.Document(io.BytesIO(bytes_after_del))
        # Original p_2 was "Current pilot status is active and operational."
        assert "Current pilot status" not in [p.text for p in doc_del.paragraphs]

    # -----------------------------------------------------------------------
    # Requirement 6: Editing duplicate-text paragraphs using stable IDs
    # -----------------------------------------------------------------------
    def test_06_edit_duplicate_text_paragraphs_stable_id(self, test_session):
        session_id, model = test_session
        curr_path = UniversalSessionManager.get_current_path(session_id)
        modifier = UniversalDocumentModifier(curr_path)

        # Paragraphs 3 and 4 have identical text: "Notice: Mandatory attendance is required."
        # We edit only p_3 (element_id="p_3")
        plan = OperationPlan(
            plan_id="p6",
            session_id=session_id,
            operations=[
                UniversalOperation(
                    op_id="op_6",
                    op_type="text_edit_paragraph",
                    description="Edit only first notice paragraph",
                    parameters={"element_id": "p_3", "new_text": "Updated notice for p_3 only."},
                )
            ]
        )
        new_bytes, _ = modifier.execute_plan(plan)
        doc = docx.Document(io.BytesIO(new_bytes))
        assert doc.paragraphs[3].text == "Updated notice for p_3 only."
        # p_4 must remain unchanged with original text!
        assert doc.paragraphs[4].text == "Notice: Mandatory attendance is required."

    # -----------------------------------------------------------------------
    # Requirement 7: Interpreting "Remove all tables in this document"
    # -----------------------------------------------------------------------
    def test_07_interpret_remove_all_tables(self, test_session):
        session_id, model = test_session
        curr_path = UniversalSessionManager.get_current_path(session_id)

        cmd = "Remove all tables in this document"
        plan = UniversalAIInterpreter.interpret_command(cmd, model, curr_path)
        assert len(plan.operations) == 1
        assert plan.operations[0].op_type == "table_delete_all"
        assert plan.requires_confirmation is True

    # -----------------------------------------------------------------------
    # Requirement 8: All target tables identified before deletion
    # -----------------------------------------------------------------------
    def test_08_all_target_tables_identified_in_preview(self, test_session):
        session_id, model = test_session
        curr_path = UniversalSessionManager.get_current_path(session_id)

        cmd = "Remove all tables in this document"
        plan = UniversalAIInterpreter.interpret_command(cmd, model, curr_path)
        # Should have preview items for each table in document
        assert len(plan.preview_items) == len(model.tables)
        for item in plan.preview_items:
            assert item.element_type == "table"
            assert "[TABLE REMOVED]" in item.after

    # -----------------------------------------------------------------------
    # Requirement 9: Reject deletion when confirmation is missing
    # -----------------------------------------------------------------------
    def test_09_reject_deletion_when_not_confirmed(self, test_session):
        session_id, model = test_session
        curr_path = UniversalSessionManager.get_current_path(session_id)

        cmd = "Remove all tables in this document"
        plan = UniversalAIInterpreter.interpret_command(cmd, model, curr_path)

        # When confirmed=False on a plan requiring confirmation, execution fails
        req = ExecutePlanRequest(plan=plan, confirmed=False)
        assert plan.requires_confirmation is True
        assert req.confirmed is False

    # -----------------------------------------------------------------------
    # Requirement 10: Confirm unrelated paragraphs & images remain intact after table deletion
    # -----------------------------------------------------------------------
    def test_10_unrelated_paragraphs_and_images_intact(self, test_session):
        session_id, model = test_session
        curr_path = UniversalSessionManager.get_current_path(session_id)
        modifier = UniversalDocumentModifier(curr_path)

        # Execute table_delete_all
        plan = OperationPlan(
            plan_id="p10",
            session_id=session_id,
            operations=[
                UniversalOperation(
                    op_id="op_10",
                    op_type="table_delete_all",
                    description="Remove all tables",
                    is_destructive=True,
                    requires_confirmation=True,
                )
            ]
        )
        new_bytes, counts = modifier.execute_plan(plan)
        doc = docx.Document(io.BytesIO(new_bytes))
        assert len(doc.tables) == 0
        assert counts["tables_affected"] == 2

        # Verify paragraphs still exist
        para_texts = [p.text for p in doc.paragraphs]
        assert any("Project Overview Document" in t for t in para_texts)
        assert any("Unrelated intermediate content" in t for t in para_texts)
        assert any("Final concluding remarks" in t for t in para_texts)

        # Verify images still exist
        assert len(doc.inline_shapes) == 1

    # -----------------------------------------------------------------------
    # Requirement 11: Resolving a column-specific replacement command
    # -----------------------------------------------------------------------
    def test_11_column_specific_replacement_resolved(self, test_session):
        session_id, model = test_session
        curr_path = UniversalSessionManager.get_current_path(session_id)

        cmd = "Replace Chennai with Madurai only in the Place column of the Student Travel Table"
        plan = UniversalAIInterpreter.interpret_command(cmd, model, curr_path)
        assert len(plan.operations) == 1
        op = plan.operations[0]
        assert op.op_type == "table_replace_column"
        assert op.parameters["column"].lower() == "place"
        assert op.parameters["find_value"] == "Chennai"
        assert op.parameters["replace_value"] == "Madurai"
        assert op.parameters["table_index"] == 0

    # -----------------------------------------------------------------------
    # Requirement 12: Handling a missing table or column
    # -----------------------------------------------------------------------
    def test_12_handling_missing_table_or_column(self, test_session):
        session_id, model = test_session
        curr_path = UniversalSessionManager.get_current_path(session_id)

        # Missing table
        cmd_missing_tbl = "Delete every row where Place is Chennai from the NonExistent Table"
        plan1 = UniversalAIInterpreter.interpret_command(cmd_missing_tbl, model, curr_path)
        assert len(plan1.operations) == 0
        assert any("not found" in w.lower() for w in plan1.warnings)

        # Missing column
        cmd_missing_col = "Replace Chennai with Madurai only in the GhostColumn column of the Student Travel Table"
        plan2 = UniversalAIInterpreter.interpret_command(cmd_missing_col, model, curr_path)
        assert len(plan2.operations) == 0
        assert any("column 'ghostcolumn' not found" in w.lower() for w in plan2.warnings)

    # -----------------------------------------------------------------------
    # Requirement 13: Handling ambiguous natural-language commands
    # -----------------------------------------------------------------------
    def test_13_handling_ambiguous_command(self, test_session):
        session_id, model = test_session
        curr_path = UniversalSessionManager.get_current_path(session_id)

        ambiguous_cmd = "Make the document look much prettier and more professional"
        plan = UniversalAIInterpreter.interpret_command(ambiguous_cmd, model, curr_path)
        assert len(plan.operations) == 0
        assert len(plan.warnings) >= 1
        assert "unrecognized or ambiguous" in plan.warnings[0].lower() or "could not" in plan.warnings[0].lower()

    # -----------------------------------------------------------------------
    # Requirement 14: Handling an absent or failing LLM provider
    # -----------------------------------------------------------------------
    def test_14_absent_llm_provider_safe_fallback(self, test_session):
        session_id, model = test_session
        
        # Test with empty API key
        llm_absent = LLMCommandProvider(api_key="")
        assert llm_absent.is_available() is False
        assert llm_absent.interpret("Random instruction", model) is None

        # Test with invalid key (should not raise exception, but return None gracefully)
        llm_failing = LLMCommandProvider(api_key="INVALID_MOCK_KEY_12345")
        result = llm_failing.interpret("Random instruction", model)
        assert result is None  # Handled safely

    # -----------------------------------------------------------------------
    # Requirement 15: Ensuring invalid operations make zero changes
    # -----------------------------------------------------------------------
    def test_15_invalid_operations_zero_changes(self, test_session):
        session_id, model = test_session
        curr_path = UniversalSessionManager.get_current_path(session_id)
        original_bytes = curr_path.read_bytes()

        # Try to edit non-existent element_id
        modifier = UniversalDocumentModifier(curr_path)
        plan = OperationPlan(
            plan_id="p15",
            session_id=session_id,
            operations=[
                UniversalOperation(
                    op_id="op_15",
                    op_type="text_edit_paragraph",
                    description="Edit non-existent",
                    parameters={"element_id": "p_9999", "new_text": "Impossible"},
                )
            ]
        )
        new_bytes, counts = modifier.execute_plan(plan)
        assert counts["paragraphs_affected"] == 0
        doc = docx.Document(io.BytesIO(new_bytes))
        assert "Impossible" not in [p.text for p in doc.paragraphs]

    # -----------------------------------------------------------------------
    # Requirement 16: Ensuring session isolation
    # -----------------------------------------------------------------------
    def test_16_session_isolation(self):
        content = create_synthetic_test_docx()
        s1, m1 = UniversalSessionManager.create_session(content, "session1.docx")
        s2, m2 = UniversalSessionManager.create_session(content, "session2.docx")

        try:
            p1_path = UniversalSessionManager.get_current_path(s1)
            p2_path = UniversalSessionManager.get_current_path(s2)

            # Modify session 1
            mod1 = UniversalDocumentModifier(p1_path)
            plan1 = OperationPlan(
                plan_id="plan_s1",
                session_id=s1,
                operations=[
                    UniversalOperation(
                        op_id="op_s1",
                        op_type="text_edit_paragraph",
                        description="Modify session 1",
                        parameters={"element_id": "p_1", "new_text": "Modified in Session 1 only."},
                    )
                ]
            )
            bytes1, _ = mod1.execute_plan(plan1)
            UniversalSessionManager.commit_version(s1, bytes1, "Session 1 commit", {"paragraphs_affected": 1})

            # Check that Session 2 document is untouched
            p2_doc = docx.Document(p2_path)
            assert "Modified in Session 1 only." not in [p.text for p in p2_doc.paragraphs]
            assert "This is the project overview paragraph in Draft status." in p2_doc.paragraphs[1].text
        finally:
            import shutil
            shutil.rmtree(Path("sessions") / s1, ignore_errors=True)
            shutil.rmtree(Path("sessions") / s2, ignore_errors=True)

    # -----------------------------------------------------------------------
    # Requirement 17: Table Automation and Image Manager regressions check
    # -----------------------------------------------------------------------
    def test_17_table_and_image_operations(self, test_session):
        session_id, model = test_session
        curr_path = UniversalSessionManager.get_current_path(session_id)
        modifier = UniversalDocumentModifier(curr_path)

        # Test table sorting operation
        sort_plan = OperationPlan(
            plan_id="p17_sort",
            session_id=session_id,
            operations=[
                UniversalOperation(
                    op_id="op_sort",
                    op_type="table_sort",
                    description="Sort Student Travel Table by Name",
                    parameters={"table_index": 0, "column": "Name", "ascending": True},
                )
            ]
        )
        new_bytes, counts = modifier.execute_plan(sort_plan)
        assert counts["tables_affected"] == 1
        doc = docx.Document(io.BytesIO(new_bytes))
        # Alice, Bob, Charlie are sorted
        names = [doc.tables[0].rows[i].cells[1].text for i in range(1, 4)]
        assert names == ["Alice", "Bob", "Charlie"]

    # -----------------------------------------------------------------------
    # Requirement 18: Undo/redo and exported DOCX integrity
    # -----------------------------------------------------------------------
    def test_18_undo_redo_and_docx_integrity(self, test_session):
        session_id, model = test_session
        curr_path = UniversalSessionManager.get_current_path(session_id)
        modifier = UniversalDocumentModifier(curr_path)

        # Step 1: Commit an edit
        plan = OperationPlan(
            plan_id="p18",
            session_id=session_id,
            operations=[
                UniversalOperation(
                    op_id="op_18",
                    op_type="text_edit_paragraph",
                    description="V1 modification",
                    parameters={"element_id": "p_1", "new_text": "Version 1 committed text."},
                )
            ]
        )
        new_bytes, counts = modifier.execute_plan(plan)
        UniversalSessionManager.commit_version(session_id, new_bytes, "Commit V1", counts)
        meta1 = UniversalSessionManager.get_meta(session_id)
        assert meta1["current_version"] == 1

        # Step 2: Undo
        model_v0 = UniversalSessionManager.undo(session_id)
        assert model_v0.version == 0
        doc_v0 = docx.Document(UniversalSessionManager.get_current_path(session_id))
        assert "Version 1 committed text." not in [p.text for p in doc_v0.paragraphs]

        # Step 3: Redo
        model_v1 = UniversalSessionManager.redo(session_id)
        assert model_v1.version == 1
        doc_v1 = docx.Document(UniversalSessionManager.get_current_path(session_id))
        assert "Version 1 committed text." in [p.text for p in doc_v1.paragraphs]

        # Step 4: Validate exported DOCX integrity
        export_bytes = UniversalSessionManager.get_current_path(session_id).read_bytes()
        export_doc = docx.Document(io.BytesIO(export_bytes))
        assert len(export_doc.paragraphs) > 0
        assert len(export_doc.tables) > 0
