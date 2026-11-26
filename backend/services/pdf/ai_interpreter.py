import re
import uuid
from pathlib import Path
from typing import List, Optional

from backend.models.pdf_schemas import (
    PdfStructuralModel,
    PdfOperationPlan,
    PdfOperation,
)
from backend.services.pdf.modifier import PdfModifier

class PdfAIInterpreter:
    """
    Dedicated AI Command Interpreter for Universal PDF Automation.
    Strictly isolated: does not import or execute any DOCX or report-specific logic.
    Grounds natural-language instructions against the PDF structural model.
    """

    @classmethod
    def _clean_command(cls, text: str) -> str:
        t = text.strip()
        t = re.sub(r'[\.\?\!]+$', '', t).strip()
        return t

    @classmethod
    def interpret_command(
        cls,
        command: str,
        model: PdfStructuralModel,
        pdf_path: Path,
        selected_pages: Optional[List[int]] = None,
    ) -> PdfOperationPlan:
        cmd_raw = command.strip()
        cmd = cls._clean_command(cmd_raw)
        plan_id = f"pdf_plan_{uuid.uuid4().hex[:10]}"
        operations: List[PdfOperation] = []
        warnings: List[str] = []
        total_pages = model.page_count

        # ===================================================================
        # 1. ROTATE ALL PAGES
        # e.g., "Rotate all pages by 90 degrees", "Rotate all pages 180"
        # ===================================================================
        if re.search(r"rotate\s+all\s+(?:the\s+)?pages(?:\s+by)?\s+(\d+)(?:\s*deg(?:rees)?)?", cmd, re.IGNORECASE):
            angle_str = re.search(r"rotate\s+all\s+(?:the\s+)?pages(?:\s+by)?\s+(\d+)", cmd, re.IGNORECASE).group(1)
            angle = int(angle_str)
            op = PdfOperation(
                op_id=f"op_{len(operations)}",
                op_type="page_rotate",
                description=f"Rotate all {total_pages} pages by {angle}°",
                parameters={"pages": "all", "angle": angle},
                is_destructive=False,
                requires_confirmation=False,
            )
            operations.append(op)

        # ===================================================================
        # 2. ROTATE SPECIFIC PAGE
        # e.g., "Rotate page 2 by 90 degrees", "Rotate page 1 clockwise"
        # ===================================================================
        elif re.search(r"rotate\s+page\s+(\d+)(?:\s+(?:by\s+)?(\d+)(?:\s*deg(?:rees)?)?|\s+(clockwise|counter-clockwise))?", cmd, re.IGNORECASE):
            m = re.search(r"rotate\s+page\s+(\d+)(?:\s+(?:by\s+)?(\d+)(?:\s*deg(?:rees)?)?|\s+(clockwise|counter-clockwise))?", cmd, re.IGNORECASE)
            p_num = int(m.group(1))
            angle_raw = m.group(2)
            dir_raw = m.group(3)

            angle = 90
            if angle_raw:
                angle = int(angle_raw)
            elif dir_raw and "counter" in dir_raw.lower():
                angle = 270

            if 1 <= p_num <= total_pages:
                op = PdfOperation(
                    op_id=f"op_{len(operations)}",
                    op_type="page_rotate",
                    description=f"Rotate Page {p_num} by {angle}°",
                    parameters={"pages": [p_num], "angle": angle},
                    is_destructive=False,
                    requires_confirmation=False,
                )
                operations.append(op)
            else:
                warnings.append(f"Page {p_num} does not exist. The PDF has {total_pages} page(s).")

        # ===================================================================
        # 3. DELETE PAGE RANGE (e.g., "Delete pages 2 to 4")
        # ===================================================================
        elif re.search(r"(?:delete|remove)\s+pages?\s+(\d+)\s+(?:to|through|-)\s+(\d+)", cmd, re.IGNORECASE):
            m = re.search(r"(?:delete|remove)\s+pages?\s+(\d+)\s+(?:to|through|-)\s+(\d+)", cmd, re.IGNORECASE)
            start_p = int(m.group(1))
            end_p = int(m.group(2))
            pages_to_del = list(range(start_p, end_p + 1))
            valid_pages = [p for p in pages_to_del if 1 <= p <= total_pages]

            if len(valid_pages) >= total_pages:
                warnings.append("Cannot delete all pages in document. At least 1 page must remain.")
            elif not valid_pages:
                warnings.append(f"Pages {start_p}-{end_p} do not exist in document.")
            else:
                op = PdfOperation(
                    op_id=f"op_{len(operations)}",
                    op_type="page_delete",
                    description=f"Delete Pages {valid_pages[0]} to {valid_pages[-1]} ({len(valid_pages)} pages)",
                    parameters={"pages": valid_pages},
                    is_destructive=True,
                    requires_confirmation=True,
                )
                operations.append(op)

        # ===================================================================
        # 4. DELETE SINGLE PAGE (e.g., "Delete page 3")
        # ===================================================================
        elif re.search(r"(?:delete|remove)\s+page\s+(\d+)$", cmd, re.IGNORECASE):
            m = re.search(r"(?:delete|remove)\s+page\s+(\d+)$", cmd, re.IGNORECASE)
            p_num = int(m.group(1))
            if total_pages <= 1:
                warnings.append("Cannot delete the only page in the PDF. Documents must have at least 1 page.")
            elif 1 <= p_num <= total_pages:
                op = PdfOperation(
                    op_id=f"op_{len(operations)}",
                    op_type="page_delete",
                    description=f"Delete Page {p_num}",
                    parameters={"pages": [p_num]},
                    is_destructive=True,
                    requires_confirmation=True,
                )
                operations.append(op)
            else:
                warnings.append(f"Page {p_num} does not exist. The PDF has {total_pages} page(s).")

        # ===================================================================
        # 5. REORDER PAGE (e.g., "Move page 1 to the end", "Move page 3 to page 1")
        # ===================================================================
        elif re.search(r"move\s+page\s+(\d+)\s+to\s+(?:the\s+)?(?:end|page\s+(\d+)|position\s+(\d+))", cmd, re.IGNORECASE):
            m = re.search(r"move\s+page\s+(\d+)\s+to\s+(?:the\s+)?(?:end|page\s+(\d+)|position\s+(\d+))", cmd, re.IGNORECASE)
            from_p = int(m.group(1))
            to_p = total_pages if "end" in cmd.lower() else int(m.group(2) or m.group(3))

            if 1 <= from_p <= total_pages and 1 <= to_p <= total_pages:
                op = PdfOperation(
                    op_id=f"op_{len(operations)}",
                    op_type="page_reorder",
                    description=f"Move Page {from_p} to position {to_p}",
                    parameters={"from_page": from_p, "to_page": to_p},
                    is_destructive=False,
                    requires_confirmation=False,
                )
                operations.append(op)
            else:
                warnings.append(f"Invalid page positions ({from_p} -> {to_p}). Document has {total_pages} pages.")

        # ===================================================================
        # 6. INSERT BLANK PAGE (e.g., "Insert blank page after page 2")
        # ===================================================================
        elif re.search(r"insert\s+(?:a\s+)?blank\s+page\s+(before|after)\s+page\s+(\d+)", cmd, re.IGNORECASE):
            m = re.search(r"insert\s+(?:a\s+)?blank\s+page\s+(before|after)\s+page\s+(\d+)", cmd, re.IGNORECASE)
            pos = m.group(1).lower()
            ref_p = int(m.group(2))
            if 1 <= ref_p <= total_pages:
                op = PdfOperation(
                    op_id=f"op_{len(operations)}",
                    op_type="page_insert_blank",
                    description=f"Insert blank page {pos} Page {ref_p}",
                    parameters={"reference_page": ref_p, "position": pos},
                    is_destructive=False,
                    requires_confirmation=False,
                )
                operations.append(op)
            else:
                warnings.append(f"Reference Page {ref_p} does not exist.")

        # ===================================================================
        # 7. REMOVE ALL HYPERLINKS
        # ===================================================================
        elif re.search(r"(?:remove|delete)\s+all\s+(?:hyper)?links(?:\s+from\s+(?:this|the)\s+pdf)?", cmd, re.IGNORECASE):
            op = PdfOperation(
                op_id=f"op_{len(operations)}",
                op_type="link_remove_all",
                description="Remove all hyperlink annotations from the PDF",
                parameters={},
                is_destructive=False,
                requires_confirmation=False,
            )
            operations.append(op)

        # ===================================================================
        # 8. ADD LINK TO URL
        # e.g., "Add link to https://example.com on page 1"
        # ===================================================================
        elif re.search(r"add\s+(?:a\s+)?link\s+to\s+[\'\"]?([^\'\"]+?)[\'\"]?\s+on\s+page\s+(\d+)", cmd, re.IGNORECASE):
            m = re.search(r"add\s+(?:a\s+)?link\s+to\s+[\'\"]?([^\'\"]+?)[\'\"]?\s+on\s+page\s+(\d+)", cmd, re.IGNORECASE)
            url = m.group(1).strip()
            page_num = int(m.group(2))
            if 1 <= page_num <= total_pages:
                op = PdfOperation(
                    op_id=f"op_{len(operations)}",
                    op_type="link_add",
                    description=f"Add hyperlink to '{url}' on Page {page_num}",
                    parameters={"page_number": page_num, "url": url},
                    is_destructive=False,
                    requires_confirmation=False,
                )
                operations.append(op)
            else:
                warnings.append(f"Page {page_num} does not exist.")

        # ===================================================================
        # 9. SET DOCUMENT METADATA
        # e.g., "Set document title to 'Quarterly Review 2026'"
        # e.g., "Set author to 'Engineering Team'"
        # ===================================================================
        elif re.search(r"set\s+(?:document\s+)?(title|author|subject|keywords)\s+(?:to|=)\s*[\'\"]?([^\'\"]+?)[\'\"]?$", cmd, re.IGNORECASE):
            m = re.search(r"set\s+(?:document\s+)?(title|author|subject|keywords)\s+(?:to|=)\s*[\'\"]?([^\'\"]+?)[\'\"]?$", cmd, re.IGNORECASE)
            field_name = m.group(1).lower()
            field_val = m.group(2).strip()
            op = PdfOperation(
                op_id=f"op_{len(operations)}",
                op_type="metadata_update",
                description=f"Set PDF {field_name.capitalize()} to '{field_val}'",
                parameters={field_name: field_val},
                is_destructive=False,
                requires_confirmation=False,
            )
            operations.append(op)

        # ===================================================================
        # 10. CLEAR DOCUMENT METADATA
        # e.g., "Clear all metadata", "Strip document metadata"
        # ===================================================================
        elif re.search(r"(?:clear|strip|remove)\s+(?:all\s+)?(?:document\s+)?metadata", cmd, re.IGNORECASE):
            op = PdfOperation(
                op_id=f"op_{len(operations)}",
                op_type="metadata_clear",
                description="Clear and sanitize all document metadata",
                parameters={},
                is_destructive=False,
                requires_confirmation=False,
            )
            operations.append(op)

        # Ambiguous / unhandled fallback
        if not operations and not warnings:
            warnings.append(
                f"Unrecognized or ambiguous PDF command: '{command}'. "
                "Supported operations include: 'Rotate page X by 90 degrees', 'Rotate all pages 180', "
                "'Delete page X', 'Move page X to position Y', 'Insert blank page after page X', "
                "'Set title to ...', 'Set author to ...', or 'Remove all hyperlinks'."
            )

        plan = PdfOperationPlan(
            plan_id=plan_id,
            session_id=model.session_id,
            user_instruction=command,
            operations=operations,
            warnings=warnings,
        )

        modifier = PdfModifier(pdf_path)
        return modifier.preview_plan(plan)
