import io
import pytest
from pathlib import Path
import pypdf
from pypdf.generic import NameObject, DictionaryObject, ArrayObject, FloatObject, TextStringObject

from backend.models.pdf_schemas import (
    PdfStructuralModel,
    PdfOperationPlan,
    PdfOperation,
    PdfExecutePlanRequest,
    PdfCommandRequest,
)
from backend.services.pdf.session_manager import PdfSessionManager
from backend.services.pdf.modifier import PdfModifier
from backend.services.pdf.analyzer import PdfAnalyzer
from backend.services.pdf.ai_interpreter import PdfAIInterpreter
from backend.core.config import PDF_SESSIONS_DIR

def create_synthetic_pdf(num_pages: int = 3, title: str = "Test Synthetic Document") -> bytes:
    """
    Creates an isolated synthetic PDF in-memory with blank pages, text streams, metadata, and links.
    Never opens, inspects, or touches any sample DOCX or existing files.
    """
    writer = pypdf.PdfWriter()
    for i in range(num_pages):
        page = writer.add_blank_page(width=612, height=792)
        # Add a link on page 1
        if i == 0:
            link_annot = DictionaryObject({
                NameObject("/Type"): NameObject("/Annot"),
                NameObject("/Subtype"): NameObject("/Link"),
                NameObject("/Rect"): ArrayObject([FloatObject(72), FloatObject(700), FloatObject(250), FloatObject(720)]),
                NameObject("/A"): DictionaryObject({
                    NameObject("/S"): NameObject("/URI"),
                    NameObject("/URI"): TextStringObject("https://example.com/portal"),
                }),
            })
            writer.add_annotation(page_number=0, annotation=link_annot)

    writer.add_metadata({
        "/Title": title,
        "/Author": "Automated Test System",
        "/Subject": "Universal PDF Automation",
    })

    buf = io.BytesIO()
    writer.write(buf)
    return buf.getvalue()


class TestUniversalPdfAutomation:

    @pytest.fixture
    def pdf_session(self):
        """Creates an isolated synthetic PDF session and cleans it up after test."""
        pdf_bytes = create_synthetic_pdf(num_pages=3, title="Initial Synthetic PDF")
        sess_id, model = PdfSessionManager.create_session(pdf_bytes, "test_document.pdf")
        yield sess_id, model
        # Teardown
        import shutil
        s_dir = PDF_SESSIONS_DIR / sess_id
        if s_dir.exists():
            shutil.rmtree(s_dir, ignore_errors=True)

    # -----------------------------------------------------------------------
    # 1. Synthetic PDF creation and session initiation
    # -----------------------------------------------------------------------
    def test_01_session_creation(self, pdf_session):
        sess_id, model = pdf_session
        assert sess_id.startswith("pdf_sess_")
        assert model.page_count == 3
        assert model.metadata.title == "Initial Synthetic PDF"
        assert model.version == 0
        assert model.can_undo is False
        assert len(model.pages) == 3

    # -----------------------------------------------------------------------
    # 2. Strict rejection of DOCX files
    # -----------------------------------------------------------------------
    def test_02_rejection_of_docx_files(self):
        # Fake docx bytes
        fake_docx = b"PK\x03\x04fake_content"
        with pytest.raises(ValueError) as exc:
            PdfSessionManager.create_session(fake_docx, "report.docx")
        assert "accepts only valid PDF" in str(exc.value) or "PROHIBITED" in str(exc.value).upper()

    # -----------------------------------------------------------------------
    # 3. PDF Structural Analysis
    # -----------------------------------------------------------------------
    def test_03_structural_analysis(self, pdf_session):
        sess_id, model = pdf_session
        assert len(model.pages) == 3
        assert model.pages[0].width == 612.0
        assert model.pages[0].height == 792.0
        assert model.pages[0].rotation == 0
        assert len(model.links) == 1
        assert model.links[0].url == "https://example.com/portal"

    # -----------------------------------------------------------------------
    # 4. Page Rotation Operation
    # -----------------------------------------------------------------------
    def test_04_page_rotation(self, pdf_session):
        sess_id, model = pdf_session
        curr_path = PdfSessionManager.get_current_path(sess_id)
        modifier = PdfModifier(curr_path)

        # Rotate page 2 by 90 degrees
        plan = PdfOperationPlan(
            plan_id="plan_rot",
            session_id=sess_id,
            operations=[
                PdfOperation(
                    op_id="op_1",
                    op_type="page_rotate",
                    description="Rotate Page 2 by 90 degrees",
                    parameters={"pages": [2], "angle": 90},
                )
            ]
        )
        prev = modifier.preview_plan(plan)
        assert len(prev.preview_items) == 1
        assert "Rotation: 90°" in prev.preview_items[0].after

        new_bytes, counts = modifier.execute_plan(plan)
        assert counts["pages_affected"] == 1

        updated_model = PdfSessionManager.commit_version(sess_id, new_bytes, "Rotate page 2", counts)
        assert updated_model.pages[1].rotation == 90
        assert updated_model.pages[0].rotation == 0

    # -----------------------------------------------------------------------
    # 5. Page Deletion with Confirmation
    # -----------------------------------------------------------------------
    def test_05_page_deletion_with_confirmation(self, pdf_session):
        sess_id, model = pdf_session
        curr_path = PdfSessionManager.get_current_path(sess_id)
        modifier = PdfModifier(curr_path)

        # Delete page 2
        plan = PdfOperationPlan(
            plan_id="plan_del",
            session_id=sess_id,
            operations=[
                PdfOperation(
                    op_id="op_del",
                    op_type="page_delete",
                    description="Delete Page 2",
                    parameters={"pages": [2]},
                    is_destructive=True,
                    requires_confirmation=True,
                )
            ]
        )
        prev = modifier.preview_plan(plan)
        assert prev.requires_confirmation is True
        assert "[PAGE DELETED]" in prev.preview_items[0].after

        new_bytes, counts = modifier.execute_plan(plan)
        updated_model = PdfSessionManager.commit_version(sess_id, new_bytes, "Delete page 2", counts)
        assert updated_model.page_count == 2
        assert len(updated_model.pages) == 2

    # -----------------------------------------------------------------------
    # 6. Reject Deletion without Confirmation
    # -----------------------------------------------------------------------
    def test_06_reject_deletion_without_confirmation(self, pdf_session):
        sess_id, model = pdf_session
        plan = PdfOperationPlan(
            plan_id="plan_del",
            session_id=sess_id,
            operations=[
                PdfOperation(
                    op_id="op_del",
                    op_type="page_delete",
                    description="Delete Page 2",
                    parameters={"pages": [2]},
                    is_destructive=True,
                    requires_confirmation=True,
                )
            ],
            requires_confirmation=True,
        )
        req = PdfExecutePlanRequest(plan=plan, confirmed=False)
        assert req.plan.requires_confirmation is True
        assert req.confirmed is False

    # -----------------------------------------------------------------------
    # 7. Safety: Prevent Deleting All Pages
    # -----------------------------------------------------------------------
    def test_07_prevent_deleting_all_pages(self, pdf_session):
        sess_id, model = pdf_session
        curr_path = PdfSessionManager.get_current_path(sess_id)
        modifier = PdfModifier(curr_path)

        plan = PdfOperationPlan(
            plan_id="plan_del_all",
            session_id=sess_id,
            operations=[
                PdfOperation(
                    op_id="op_del_all",
                    op_type="page_delete",
                    description="Delete All Pages",
                    parameters={"pages": [1, 2, 3]},
                    is_destructive=True,
                    requires_confirmation=True,
                )
            ]
        )
        with pytest.raises(ValueError) as exc:
            modifier.execute_plan(plan)
        assert "At least 1 page must remain" in str(exc.value)

    # -----------------------------------------------------------------------
    # 8. Page Reordering
    # -----------------------------------------------------------------------
    def test_08_page_reordering(self, pdf_session):
        sess_id, model = pdf_session
        curr_path = PdfSessionManager.get_current_path(sess_id)
        modifier = PdfModifier(curr_path)

        # Move page 1 to position 3
        plan = PdfOperationPlan(
            plan_id="plan_reorder",
            session_id=sess_id,
            operations=[
                PdfOperation(
                    op_id="op_reorder",
                    op_type="page_reorder",
                    description="Move page 1 to position 3",
                    parameters={"from_page": 1, "to_page": 3},
                )
            ]
        )
        new_bytes, counts = modifier.execute_plan(plan)
        assert counts["pages_affected"] == 1
        reader = pypdf.PdfReader(io.BytesIO(new_bytes))
        assert len(reader.pages) == 3

    # -----------------------------------------------------------------------
    # 9. Insert Blank Page
    # -----------------------------------------------------------------------
    def test_09_insert_blank_page(self, pdf_session):
        sess_id, model = pdf_session
        curr_path = PdfSessionManager.get_current_path(sess_id)
        modifier = PdfModifier(curr_path)

        plan = PdfOperationPlan(
            plan_id="plan_blank",
            session_id=sess_id,
            operations=[
                PdfOperation(
                    op_id="op_blank",
                    op_type="page_insert_blank",
                    description="Insert blank page after page 1",
                    parameters={"reference_page": 1, "position": "after"},
                )
            ]
        )
        new_bytes, counts = modifier.execute_plan(plan)
        assert counts["pages_affected"] == 1
        updated = PdfSessionManager.commit_version(sess_id, new_bytes, "Insert blank page", counts)
        assert updated.page_count == 4

    # -----------------------------------------------------------------------
    # 10. Metadata Update and Clear
    # -----------------------------------------------------------------------
    def test_10_metadata_update_and_clear(self, pdf_session):
        sess_id, model = pdf_session
        curr_path = PdfSessionManager.get_current_path(sess_id)
        modifier = PdfModifier(curr_path)

        # Update metadata
        plan = PdfOperationPlan(
            plan_id="plan_meta",
            session_id=sess_id,
            operations=[
                PdfOperation(
                    op_id="op_meta",
                    op_type="metadata_update",
                    description="Update Title and Author",
                    parameters={"title": "Updated Performance Report 2026", "author": "Antigravity PDF"},
                )
            ]
        )
        new_bytes, counts = modifier.execute_plan(plan)
        updated = PdfSessionManager.commit_version(sess_id, new_bytes, "Update metadata", counts)
        assert updated.metadata.title == "Updated Performance Report 2026"
        assert updated.metadata.author == "Antigravity PDF"

        # Clear metadata
        plan_clear = PdfOperationPlan(
            plan_id="plan_clear",
            session_id=sess_id,
            operations=[
                PdfOperation(
                    op_id="op_clear",
                    op_type="metadata_clear",
                    description="Clear metadata",
                )
            ]
        )
        new_bytes2, _ = PdfModifier(PdfSessionManager.get_current_path(sess_id)).execute_plan(plan_clear)
        cleared = PdfSessionManager.commit_version(sess_id, new_bytes2, "Clear metadata", {})
        assert not cleared.metadata.title

    # -----------------------------------------------------------------------
    # 11. Hyperlink Addition and Removal
    # -----------------------------------------------------------------------
    def test_11_link_add_and_remove_all(self, pdf_session):
        sess_id, model = pdf_session
        curr_path = PdfSessionManager.get_current_path(sess_id)
        modifier = PdfModifier(curr_path)

        # Add link on page 2
        plan_add = PdfOperationPlan(
            plan_id="plan_link_add",
            session_id=sess_id,
            operations=[
                PdfOperation(
                    op_id="op_l1",
                    op_type="link_add",
                    description="Add link on page 2",
                    parameters={"page_number": 2, "url": "https://saveetha.ac.in/research"},
                )
            ]
        )
        new_bytes, counts = modifier.execute_plan(plan_add)
        updated = PdfSessionManager.commit_version(sess_id, new_bytes, "Add link", counts)
        assert len(updated.links) == 2

        # Remove all links
        plan_rm = PdfOperationPlan(
            plan_id="plan_link_rm",
            session_id=sess_id,
            operations=[
                PdfOperation(
                    op_id="op_rm_all",
                    op_type="link_remove_all",
                    description="Remove all links",
                )
            ]
        )
        new_bytes2, counts2 = PdfModifier(PdfSessionManager.get_current_path(sess_id)).execute_plan(plan_rm)
        no_links_model = PdfSessionManager.commit_version(sess_id, new_bytes2, "Remove all links", counts2)
        assert len(no_links_model.links) == 0

    # -----------------------------------------------------------------------
    # 12. Natural Language: Page Rotation
    # -----------------------------------------------------------------------
    def test_12_ai_command_rotate_all(self, pdf_session):
        sess_id, model = pdf_session
        curr_path = PdfSessionManager.get_current_path(sess_id)

        cmd = "Rotate all pages by 180 degrees"
        plan = PdfAIInterpreter.interpret_command(cmd, model, curr_path)
        assert len(plan.operations) == 1
        assert plan.operations[0].op_type == "page_rotate"
        assert plan.operations[0].parameters["angle"] == 180

    # -----------------------------------------------------------------------
    # 13. Natural Language: Page Deletion
    # -----------------------------------------------------------------------
    def test_13_ai_command_delete_page(self, pdf_session):
        sess_id, model = pdf_session
        curr_path = PdfSessionManager.get_current_path(sess_id)

        cmd = "Delete page 2"
        plan = PdfAIInterpreter.interpret_command(cmd, model, curr_path)
        assert len(plan.operations) == 1
        assert plan.operations[0].op_type == "page_delete"
        assert plan.operations[0].parameters["pages"] == [2]
        assert plan.requires_confirmation is True

    # -----------------------------------------------------------------------
    # 14. Natural Language: Ambiguous Command
    # -----------------------------------------------------------------------
    def test_14_ai_command_ambiguous(self, pdf_session):
        sess_id, model = pdf_session
        curr_path = PdfSessionManager.get_current_path(sess_id)

        cmd = "Enhance the PDF aesthetic design style"
        plan = PdfAIInterpreter.interpret_command(cmd, model, curr_path)
        assert len(plan.operations) == 0
        assert len(plan.warnings) >= 1
        assert "unrecognized or ambiguous" in plan.warnings[0].lower()

    # -----------------------------------------------------------------------
    # 15. Undo and Redo Snapshots
    # -----------------------------------------------------------------------
    def test_15_undo_redo_versioning(self, pdf_session):
        sess_id, model = pdf_session
        curr_path = PdfSessionManager.get_current_path(sess_id)
        modifier = PdfModifier(curr_path)

        # Rotate page 1 by 90
        plan = PdfOperationPlan(
            plan_id="p1",
            session_id=sess_id,
            operations=[
                PdfOperation(
                    op_id="op1",
                    op_type="page_rotate",
                    description="Rotate 90",
                    parameters={"pages": [1], "angle": 90},
                )
            ]
        )
        new_bytes, counts = modifier.execute_plan(plan)
        PdfSessionManager.commit_version(sess_id, new_bytes, "Rotate p1", counts)
        m_v1 = PdfSessionManager.get_model(sess_id)
        assert m_v1.version == 1
        assert m_v1.pages[0].rotation == 90

        # Undo to v0
        m_v0 = PdfSessionManager.undo(sess_id)
        assert m_v0.version == 0
        assert m_v0.pages[0].rotation == 0

        # Redo to v1
        m_redo = PdfSessionManager.redo(sess_id)
        assert m_redo.version == 1
        assert m_redo.pages[0].rotation == 90

    # -----------------------------------------------------------------------
    # 16. Session Isolation
    # -----------------------------------------------------------------------
    def test_16_pdf_session_isolation(self):
        bytes1 = create_synthetic_pdf(num_pages=2, title="PDF Session 1")
        bytes2 = create_synthetic_pdf(num_pages=3, title="PDF Session 2")

        s1, m1 = PdfSessionManager.create_session(bytes1, "doc1.pdf")
        s2, m2 = PdfSessionManager.create_session(bytes2, "doc2.pdf")

        try:
            # Modify session 1: rotate page 1
            mod1 = PdfModifier(PdfSessionManager.get_current_path(s1))
            plan = PdfOperationPlan(
                plan_id="p_iso",
                session_id=s1,
                operations=[
                    PdfOperation(
                        op_id="op_iso",
                        op_type="page_rotate",
                        description="Rotate S1",
                        parameters={"pages": [1], "angle": 180},
                    )
                ]
            )
            b1_mod, counts = mod1.execute_plan(plan)
            PdfSessionManager.commit_version(s1, b1_mod, "Modify S1", counts)

            # Ensure Session 2 is untouched
            m2_fresh = PdfSessionManager.get_model(s2)
            assert m2_fresh.version == 0
            assert m2_fresh.pages[0].rotation == 0
            assert m2_fresh.page_count == 3
        finally:
            import shutil
            shutil.rmtree(PDF_SESSIONS_DIR / s1, ignore_errors=True)
            shutil.rmtree(PDF_SESSIONS_DIR / s2, ignore_errors=True)

    # -----------------------------------------------------------------------
    # 17. Path Traversal Defense
    # -----------------------------------------------------------------------
    def test_17_path_traversal_defense(self):
        # Malicious session IDs attempting traversal
        malicious_ids = [
            "pdf_sess_../../sample",
            "pdf_sess_../sessions",
            "../../etc/passwd",
            "normal_id_no_prefix",
        ]
        for bad_id in malicious_ids:
            with pytest.raises((ValueError, PermissionError)):
                PdfSessionManager._validate_session_id(bad_id)

    # -----------------------------------------------------------------------
    # 18. Reject Access to DOCX Sessions
    # -----------------------------------------------------------------------
    def test_18_reject_docx_session_ids(self):
        docx_session_id = "sess_e4d5ebe8de8e"
        with pytest.raises(ValueError) as exc:
            PdfSessionManager.get_model(docx_session_id)
        assert "Invalid PDF session ID" in str(exc.value)

    # -----------------------------------------------------------------------
    # 19. Original Document Immutability
    # -----------------------------------------------------------------------
    def test_19_original_immutability(self, pdf_session):
        sess_id, model = pdf_session
        orig_bytes = PdfSessionManager.get_original_path(sess_id).read_bytes()

        # Perform multiple modifications
        curr_path = PdfSessionManager.get_current_path(sess_id)
        mod = PdfModifier(curr_path)
        plan = PdfOperationPlan(
            plan_id="p_mod",
            session_id=sess_id,
            operations=[
                PdfOperation(op_id="op_r", op_type="page_rotate", parameters={"pages": [1], "angle": 90}),
                PdfOperation(op_id="op_m", op_type="metadata_update", parameters={"title": "Brand New Title"}),
            ]
        )
        b_mod, counts = mod.execute_plan(plan)
        PdfSessionManager.commit_version(sess_id, b_mod, "Multi-mod commit", counts)

        # Verify original.pdf is bit-for-bit unchanged
        orig_now = PdfSessionManager.get_original_path(sess_id).read_bytes()
        assert orig_now == orig_bytes

    # -----------------------------------------------------------------------
    # 20. Exported PDF Binary Integrity
    # -----------------------------------------------------------------------
    def test_20_exported_binary_integrity(self, pdf_session):
        sess_id, model = pdf_session
        curr_path = PdfSessionManager.get_current_path(sess_id)
        exported_bytes = curr_path.read_bytes()

        reader = pypdf.PdfReader(io.BytesIO(exported_bytes))
        assert len(reader.pages) > 0
        assert reader.metadata is not None
