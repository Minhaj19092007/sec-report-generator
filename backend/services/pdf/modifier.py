import io
from pathlib import Path
from typing import Tuple, Dict, Any, List
import pypdf
from pypdf.generic import (
    NameObject,
    DictionaryObject,
    ArrayObject,
    FloatObject,
    TextStringObject,
)

from backend.models.pdf_schemas import (
    PdfOperationPlan,
    PdfOperation,
    PdfOperationPreviewItem,
)

class PdfModifier:
    """
    Dedicated modifier for applying transformations to PDF documents using pypdf.
    Strictly isolated: does not import or use any DOCX or report-specific components.
    """

    def __init__(self, pdf_path: Path):
        self.pdf_path = pdf_path

    def preview_plan(self, plan: PdfOperationPlan) -> PdfOperationPlan:
        """Calculates affected items and previews before/after without mutating the document."""
        reader = pypdf.PdfReader(str(self.pdf_path))
        total_pages = len(reader.pages)

        preview_items: List[PdfOperationPreviewItem] = []
        affected_counts: Dict[str, int] = {
            "pages_affected": 0,
            "metadata_fields_affected": 0,
            "links_affected": 0,
        }
        warnings: List[str] = list(plan.warnings) if plan.warnings else []

        for op in plan.operations:
            op_type = op.op_type
            params = op.parameters

            # 1. PAGE ROTATION
            if op_type == "page_rotate":
                target_pages = params.get("pages", "all")
                angle = int(params.get("angle", 90))
                
                page_indices = (
                    list(range(total_pages))
                    if target_pages == "all"
                    else [p - 1 for p in target_pages if 1 <= p <= total_pages]
                )

                for p_idx in page_indices:
                    orig_rot = int(reader.pages[p_idx].rotation or 0)
                    new_rot = (orig_rot + angle) % 360
                    preview_items.append(PdfOperationPreviewItem(
                        element_id=f"page_{p_idx + 1}",
                        element_type="page",
                        location=f"Page {p_idx + 1}",
                        before=f"Rotation: {orig_rot}°",
                        after=f"Rotation: {new_rot}° (+{angle}°)",
                        warning=None,
                    ))
                affected_counts["pages_affected"] += len(page_indices)

            # 2. PAGE DELETION
            elif op_type == "page_delete":
                target_pages = params.get("pages", [])
                valid_pages = [p for p in target_pages if 1 <= p <= total_pages]

                if len(valid_pages) >= total_pages:
                    warnings.append("Cannot delete all pages in document. At least 1 page must remain.")
                else:
                    for p_num in valid_pages:
                        preview_items.append(PdfOperationPreviewItem(
                            element_id=f"page_{p_num}",
                            element_type="page",
                            location=f"Page {p_num}",
                            before=f"Page {p_num} of {total_pages}",
                            after="[PAGE DELETED]",
                            warning="Destructive: Page will be permanently removed.",
                        ))
                    affected_counts["pages_affected"] += len(valid_pages)
                    op.is_destructive = True
                    op.requires_confirmation = True

            # 3. PAGE REORDERING
            elif op_type == "page_reorder":
                from_p = params.get("from_page")
                to_p = params.get("to_page")
                if from_p and to_p and 1 <= from_p <= total_pages and 1 <= to_p <= total_pages:
                    preview_items.append(PdfOperationPreviewItem(
                        element_id=f"page_{from_p}",
                        element_type="page",
                        location=f"Page {from_p}",
                        before=f"Position: {from_p}",
                        after=f"New Position: {to_p}",
                        warning=None,
                    ))
                    affected_counts["pages_affected"] += 1

            # 4. PAGE INSERT BLANK
            elif op_type == "page_insert_blank":
                ref_p = params.get("reference_page", total_pages)
                pos = params.get("position", "after")
                preview_items.append(PdfOperationPreviewItem(
                    element_id=f"page_blank_near_{ref_p}",
                    element_type="page",
                    location=f"Adjacent to Page {ref_p} ({pos})",
                    before="[N/A]",
                    after="[NEW BLANK PAGE]",
                    warning=None,
                ))
                affected_counts["pages_affected"] += 1

            # 5. METADATA UPDATE
            elif op_type == "metadata_update":
                current_meta = reader.metadata or {}
                meta_fields = ["title", "author", "subject", "keywords"]
                for f in meta_fields:
                    if f in params:
                        val = params[f]
                        old_val = getattr(current_meta, f, None) or current_meta.get(f"/{f.capitalize()}", "[Not Set]")
                        preview_items.append(PdfOperationPreviewItem(
                            element_id=f"meta_{f}",
                            element_type="metadata",
                            location=f"Metadata / {f.capitalize()}",
                            before=str(old_val),
                            after=str(val),
                            warning=None,
                        ))
                        affected_counts["metadata_fields_affected"] += 1

            # 6. METADATA CLEAR
            elif op_type == "metadata_clear":
                preview_items.append(PdfOperationPreviewItem(
                    element_id="meta_all",
                    element_type="metadata",
                    location="Document Metadata",
                    before="Active metadata fields",
                    after="[ALL METADATA CLEARED]",
                    warning="Metadata fields (Title, Author, Subject) will be stripped.",
                ))
                affected_counts["metadata_fields_affected"] += 1

            # 7. LINK ADD
            elif op_type == "link_add":
                page_num = params.get("page_number", 1)
                url = params.get("url", "")
                preview_items.append(PdfOperationPreviewItem(
                    element_id=f"link_add_p{page_num}",
                    element_type="link",
                    location=f"Page {page_num}",
                    before="[No Link]",
                    after=f"Link to {url}",
                    warning=None,
                ))
                affected_counts["links_affected"] += 1

            # 8. LINK REMOVE ALL
            elif op_type == "link_remove_all":
                total_links = 0
                for p_idx, page in enumerate(reader.pages):
                    if hasattr(page, "annotations") and page.annotations:
                        for annot in page.annotations:
                            obj = annot.get_object() if hasattr(annot, "get_object") else annot
                            if obj.get("/Subtype") == "/Link":
                                total_links += 1
                preview_items.append(PdfOperationPreviewItem(
                    element_id="links_all",
                    element_type="link",
                    location="Entire Document",
                    before=f"{total_links} hyperlinks found",
                    after="[ALL HYPERLINKS REMOVED]",
                    warning=None,
                ))
                affected_counts["links_affected"] += total_links

        plan.preview_items = preview_items
        plan.affected_counts = affected_counts
        plan.warnings = warnings

        # Confirmation rules: any destructive operation or >3 pages affected
        if (
            plan.requires_confirmation
            or any(op.requires_confirmation or op.is_destructive for op in plan.operations)
            or affected_counts.get("pages_affected", 0) >= 3
        ):
            plan.requires_confirmation = True
            plan.confirmation_message = plan.confirmation_message or (
                f"This operation modifies {len(preview_items)} elements across the PDF. Confirm to apply."
            )

        return plan

    def execute_plan(self, plan: PdfOperationPlan) -> Tuple[bytes, Dict[str, int]]:
        """Executes operations and produces new modified PDF bytes."""
        reader = pypdf.PdfReader(str(self.pdf_path))
        writer = pypdf.PdfWriter()

        # Copy all pages into writer initially
        for page in reader.pages:
            writer.add_page(page)

        # Copy existing metadata
        if reader.metadata:
            meta_copy = {}
            for k, v in reader.metadata.items():
                if k.startswith("/"):
                    meta_copy[k] = str(v)
            writer.add_metadata(meta_copy)

        summary_counts: Dict[str, int] = {
            "pages_affected": 0,
            "metadata_fields_affected": 0,
            "links_affected": 0,
        }

        for op in plan.operations:
            op_type = op.op_type
            params = op.parameters

            # 1. PAGE ROTATION
            if op_type == "page_rotate":
                target_pages = params.get("pages", "all")
                angle = int(params.get("angle", 90))

                page_indices = (
                    list(range(len(writer.pages)))
                    if target_pages == "all"
                    else [p - 1 for p in target_pages if 1 <= p <= len(writer.pages)]
                )

                for p_idx in page_indices:
                    writer.pages[p_idx].rotate(angle)
                    summary_counts["pages_affected"] += 1

            # 2. PAGE DELETION
            elif op_type == "page_delete":
                target_pages = set(params.get("pages", []))
                # Build new writer omitting deleted pages
                new_writer = pypdf.PdfWriter()
                for p_idx, page in enumerate(writer.pages):
                    if (p_idx + 1) not in target_pages:
                        new_writer.add_page(page)
                    else:
                        summary_counts["pages_affected"] += 1
                if len(new_writer.pages) == 0:
                    raise ValueError("Cannot delete all pages in PDF. At least 1 page must remain.")
                # Copy metadata
                if writer.metadata:
                    new_writer.add_metadata(writer.metadata)
                writer = new_writer

            # 3. PAGE REORDERING
            elif op_type == "page_reorder":
                from_p = params.get("from_page")
                to_p = params.get("to_page")
                if from_p and to_p and 1 <= from_p <= len(writer.pages) and 1 <= to_p <= len(writer.pages):
                    from_idx = from_p - 1
                    to_idx = to_p - 1
                    # Extract page and re-insert
                    page_to_move = writer.pages[from_idx]
                    pages_list = list(writer.pages)
                    pages_list.pop(from_idx)
                    pages_list.insert(to_idx, page_to_move)

                    new_writer = pypdf.PdfWriter()
                    for p in pages_list:
                        new_writer.add_page(p)
                    if writer.metadata:
                        new_writer.add_metadata(writer.metadata)
                    writer = new_writer
                    summary_counts["pages_affected"] += 1

            # 4. PAGE INSERT BLANK
            elif op_type == "page_insert_blank":
                ref_p = params.get("reference_page", len(writer.pages))
                pos = params.get("position", "after")
                ref_idx = max(0, min(ref_p - 1, len(writer.pages) - 1))
                ref_page = writer.pages[ref_idx]
                w = float(ref_page.mediabox.width)
                h = float(ref_page.mediabox.height)

                insert_idx = ref_idx + 1 if pos == "after" else ref_idx
                new_writer = pypdf.PdfWriter()
                for idx, page in enumerate(writer.pages):
                    if idx == insert_idx:
                        new_writer.add_blank_page(width=w, height=h)
                    new_writer.add_page(page)
                if insert_idx >= len(writer.pages):
                    new_writer.add_blank_page(width=w, height=h)

                if writer.metadata:
                    new_writer.add_metadata(writer.metadata)
                writer = new_writer
                summary_counts["pages_affected"] += 1

            # 5. METADATA UPDATE
            elif op_type == "metadata_update":
                meta_dict = {}
                field_map = {
                    "title": "/Title",
                    "author": "/Author",
                    "subject": "/Subject",
                    "keywords": "/Keywords",
                    "creator": "/Creator",
                    "producer": "/Producer",
                }
                for f, pdf_key in field_map.items():
                    if f in params:
                        meta_dict[pdf_key] = str(params[f])
                        summary_counts["metadata_fields_affected"] += 1
                if meta_dict:
                    writer.add_metadata(meta_dict)

            # 6. METADATA CLEAR
            elif op_type == "metadata_clear":
                empty_meta = {
                    "/Title": "",
                    "/Author": "",
                    "/Subject": "",
                    "/Keywords": "",
                }
                writer.add_metadata(empty_meta)
                summary_counts["metadata_fields_affected"] += 4

            # 7. LINK ADD
            elif op_type == "link_add":
                page_num = params.get("page_number", 1)
                url = params.get("url", "")
                rect = params.get("rect", [72.0, 700.0, 250.0, 720.0])
                if 1 <= page_num <= len(writer.pages) and url:
                    p_idx = page_num - 1
                    link_annot = DictionaryObject({
                        NameObject("/Type"): NameObject("/Annot"),
                        NameObject("/Subtype"): NameObject("/Link"),
                        NameObject("/Rect"): ArrayObject([FloatObject(x) for x in rect]),
                        NameObject("/A"): DictionaryObject({
                            NameObject("/S"): NameObject("/URI"),
                            NameObject("/URI"): TextStringObject(url),
                        }),
                    })
                    writer.add_annotation(page_number=p_idx, annotation=link_annot)
                    summary_counts["links_affected"] += 1

            # 8. LINK REMOVE ALL
            elif op_type == "link_remove_all":
                for page in writer.pages:
                    if "/Annots" in page:
                        annots = page["/Annots"]
                        new_annots = ArrayObject()
                        for a in annots:
                            obj = a.get_object() if hasattr(a, "get_object") else a
                            if obj.get("/Subtype") != "/Link":
                                new_annots.append(a)
                            else:
                                summary_counts["links_affected"] += 1
                        page[NameObject("/Annots")] = new_annots

        # Integrity Check
        buf = io.BytesIO()
        writer.write(buf)
        buf.seek(0)

        # Verification: reopen and check valid structure
        verify_reader = pypdf.PdfReader(buf)
        if len(verify_reader.pages) == 0:
            raise ValueError("Integrity check failed: Modified PDF contains 0 pages.")

        buf.seek(0)
        return buf.getvalue(), summary_counts
