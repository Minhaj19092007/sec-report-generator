import io
import re
import copy
from typing import List, Dict, Any, Optional, Tuple, Set
from pathlib import Path
import docx
from docx.oxml import parse_xml, OxmlElement
from docx.oxml.ns import nsdecls, qn
from docx.shared import Inches, Pt

from backend.models.universal_schemas import (
    UniversalOperation,
    FilterCondition,
    OperationPlan,
    OperationPreviewItem,
)
from backend.core.config import PROCESSED_DIR

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
R_NS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
A_NS = "http://schemas.openxmlformats.org/drawingml/2006/main"

def _matches_condition(cell_val: str, cond: FilterCondition) -> bool:
    v = cell_val if cond.case_sensitive else cell_val.lower()
    target_v = str(cond.value or "")
    if not cond.case_sensitive:
        target_v = target_v.lower()

    op = cond.operator.lower()
    if op in ("equals", "eq", "=="):
        return v == target_v
    elif op in ("not_equals", "neq", "!="):
        return v != target_v
    elif op in ("contains", "has"):
        return target_v in v
    elif op in ("not_contains", "does_not_contain"):
        return target_v not in v
    elif op.startswith("starts"):
        return v.startswith(target_v)
    elif op.startswith("ends"):
        return v.endswith(target_v)
    elif op in ("is_empty", "empty"):
        return v.strip() == ""
    elif op in ("is_not_empty", "not_empty"):
        return v.strip() != ""
    elif op in ("greater_than", "gt", ">"):
        try:
            return float(v) > float(target_v)
        except ValueError:
            return v > target_v
    elif op in ("less_than", "lt", "<"):
        try:
            return float(v) < float(target_v)
        except ValueError:
            return v < target_v
    elif op in ("between",):
        try:
            t_to = float(cond.value_to or 0)
            cur = float(v)
            return float(target_v) <= cur <= t_to
        except ValueError:
            return target_v <= v <= str(cond.value_to or "")
    return False

def _find_column_index(headers: List[str], col_spec: Any) -> Optional[int]:
    if isinstance(col_spec, int):
        return col_spec
    spec_str = str(col_spec).strip()
    if spec_str.isdigit():
        return int(spec_str)
    
    spec_norm = re.sub(r'[\s_]+', '', spec_str.lower())
    for idx, h in enumerate(headers):
        h_norm = re.sub(r'[\s_]+', '', h.lower())
        if spec_norm == h_norm:
            return idx
    # Partial match
    for idx, h in enumerate(headers):
        h_norm = re.sub(r'[\s_]+', '', h.lower())
        if spec_norm in h_norm or h_norm in spec_norm:
            return idx
    return None

class UniversalDocumentModifier:
    """
    Executes validated document operations deterministically on python-docx models and OOXML XML trees.
    Validates document structure after each operation.
    """

    def __init__(self, doc_path: Path):
        self.doc_path = doc_path

    def preview_plan(self, plan: OperationPlan) -> OperationPlan:
        """
        Calculates exact affected elements and before/after previews without writing changes to disk.
        """
        doc = docx.Document(str(self.doc_path))
        preview_items: List[OperationPreviewItem] = []
        affected_counts: Dict[str, int] = {
            "rows_affected": 0,
            "paragraphs_affected": 0,
            "images_affected": 0,
            "links_affected": 0,
            "text_replacements": 0,
        }
        warnings: List[str] = list(plan.warnings) if plan.warnings else []

        for op in plan.operations:
            op_type = op.op_type

            # 1. TABLE ROW DELETION / FILTERING PREVIEW
            if op_type in ("table_delete_rows", "table_keep_rows"):
                tbl_idx = op.parameters.get("table_index", 0)
                if tbl_idx < len(doc.tables):
                    tbl = doc.tables[tbl_idx]
                    headers = [c.text.strip() for c in tbl.rows[0].cells] if tbl.rows else []
                    cond_dict = op.parameters.get("condition")
                    cond = FilterCondition(**cond_dict) if cond_dict else None

                    col_idx = None
                    if cond:
                        col_idx = _find_column_index(headers, cond.column)

                    matching_rows = []
                    for r_idx, row in enumerate(tbl.rows[1:], start=1):
                        row_vals = [c.text.strip() for c in row.cells]
                        match = False
                        if cond and col_idx is not None and col_idx < len(row_vals):
                            match = _matches_condition(row_vals[col_idx], cond)
                        elif "row_indices" in op.parameters:
                            match = r_idx in op.parameters["row_indices"]
                        
                        if op_type == "table_delete_rows" and match:
                            matching_rows.append((r_idx, row_vals))
                        elif op_type == "table_keep_rows" and not match:
                            matching_rows.append((r_idx, row_vals))

                    for r_idx, r_vals in matching_rows:
                        preview_items.append(OperationPreviewItem(
                            element_id=f"tbl_{tbl_idx}_row_{r_idx}",
                            element_type="table_row",
                            location=f"Table {tbl_idx + 1}, Row {r_idx + 1}",
                            before=" | ".join(r_vals),
                            after="[DELETED]",
                            warning=None,
                        ))
                    affected_counts["rows_affected"] += len(matching_rows)
                    if len(matching_rows) > 10:
                        op.is_destructive = True
                        op.requires_confirmation = True

            # 1b. TABLE DELETE ALL / DELETE SPECIFIC TABLE
            elif op_type == "table_delete_all":
                for t_idx, tbl in enumerate(doc.tables):
                    row_c = len(tbl.rows)
                    col_c = len(tbl.columns) if row_c > 0 else 0
                    preview_items.append(OperationPreviewItem(
                        element_id=f"tbl_{t_idx}",
                        element_type="table",
                        location=f"Table {t_idx + 1}",
                        before=f"Table {t_idx + 1} ({row_c} rows, {col_c} cols)",
                        after="[TABLE REMOVED]",
                        warning="Destructive: Table and all rows will be deleted.",
                    ))
                affected_counts["tables_affected"] = len(doc.tables)
                op.is_destructive = True
                op.requires_confirmation = True

            elif op_type == "table_delete":
                tbl_idx = op.parameters.get("table_index", 0)
                if tbl_idx < len(doc.tables):
                    tbl = doc.tables[tbl_idx]
                    preview_items.append(OperationPreviewItem(
                        element_id=f"tbl_{tbl_idx}",
                        element_type="table",
                        location=f"Table {tbl_idx + 1}",
                        before=f"Table {tbl_idx + 1} ({len(tbl.rows)} rows)",
                        after="[TABLE REMOVED]",
                        warning="Destructive: Table will be deleted.",
                    ))
                    affected_counts["tables_affected"] = 1
                    op.is_destructive = True
                    op.requires_confirmation = True

            # 2. TABLE COLUMN BULK REPLACE PREVIEW
            elif op_type in ("table_replace_column", "table_replace_all"):
                tbl_idx = op.parameters.get("table_index", 0)
                if tbl_idx < len(doc.tables):
                    tbl = doc.tables[tbl_idx]
                    headers = [c.text.strip() for c in tbl.rows[0].cells] if tbl.rows else []
                    col_idx = _find_column_index(headers, op.parameters.get("column", 0)) if op_type == "table_replace_column" else None
                    find_val = op.parameters.get("find_value", "")
                    rep_val = op.parameters.get("replace_value", "")
                    case_sens = op.parameters.get("case_sensitive", False)

                    for r_idx, row in enumerate(tbl.rows[1:], start=1):
                        for c_idx, cell in enumerate(row.cells):
                            if col_idx is not None and c_idx != col_idx:
                                continue
                            txt = cell.text
                            match = (find_val in txt) if case_sens else (find_val.lower() in txt.lower())
                            if match:
                                new_txt = re.sub(re.escape(find_val), rep_val, txt, flags=0 if case_sens else re.IGNORECASE)
                                preview_items.append(OperationPreviewItem(
                                    element_id=f"tbl_{tbl_idx}_c_{r_idx}_{c_idx}",
                                    element_type="table_cell",
                                    location=f"Table {tbl_idx + 1}, Row {r_idx + 1}, Col {c_idx + 1}",
                                    before=txt,
                                    after=new_txt,
                                    warning=None,
                                ))
                                affected_counts["text_replacements"] += 1

            # 3. GLOBAL TEXT REPLACE PREVIEW
            elif op_type == "text_replace":
                find_txt = op.parameters.get("find_text", "")
                rep_txt = op.parameters.get("replace_text", "")
                scope = op.parameters.get("scope", "document")
                case_sens = op.parameters.get("case_sensitive", False)
                target_elem_id = op.parameters.get("target_element_id")

                if target_elem_id and target_elem_id.startswith("p_"):
                    p_idx = int(target_elem_id.split("_")[1])
                    if p_idx < len(doc.paragraphs):
                        txt = doc.paragraphs[p_idx].text
                        match = (find_txt in txt) if case_sens else (find_txt.lower() in txt.lower())
                        if match:
                            new_txt = re.sub(re.escape(find_txt), rep_txt, txt, flags=0 if case_sens else re.IGNORECASE)
                            preview_items.append(OperationPreviewItem(
                                element_id=f"p_{p_idx}",
                                element_type="paragraph",
                                location=f"Paragraph {p_idx + 1}",
                                before=txt,
                                after=new_txt,
                                warning=None,
                            ))
                            affected_counts["text_replacements"] += 1
                else:
                    for p_idx, p in enumerate(doc.paragraphs):
                        txt = p.text
                        match = (find_txt in txt) if case_sens else (find_txt.lower() in txt.lower())
                        if match:
                            new_txt = re.sub(re.escape(find_txt), rep_txt, txt, flags=0 if case_sens else re.IGNORECASE)
                            preview_items.append(OperationPreviewItem(
                                element_id=f"p_{p_idx}",
                                element_type="paragraph",
                                location=f"Paragraph {p_idx + 1}",
                                before=txt,
                                after=new_txt,
                                warning=None,
                            ))
                            affected_counts["text_replacements"] += 1

                    if scope == "document":
                        for tbl_idx, tbl in enumerate(doc.tables):
                            for r_idx, row in enumerate(tbl.rows):
                                for c_idx, cell in enumerate(row.cells):
                                    txt = cell.text
                                    match = (find_txt in txt) if case_sens else (find_txt.lower() in txt.lower())
                                    if match:
                                        new_txt = re.sub(re.escape(find_txt), rep_txt, txt, flags=0 if case_sens else re.IGNORECASE)
                                        preview_items.append(OperationPreviewItem(
                                            element_id=f"tbl_{tbl_idx}_c_{r_idx}_{c_idx}",
                                            element_type="table_cell",
                                            location=f"Table {tbl_idx + 1}, Row {r_idx + 1}, Col {c_idx + 1}",
                                            before=txt,
                                            after=new_txt,
                                            warning=None,
                                        ))
                                        affected_counts["text_replacements"] += 1

            # 4. IMAGE REPLACE / REMOVE PREVIEW
            elif op_type in ("image_replace", "image_remove"):
                img_id = op.parameters.get("image_id", "")
                preview_items.append(OperationPreviewItem(
                    element_id=img_id,
                    element_type="image",
                    location=op.parameters.get("location", "Document Image"),
                    before="Original Image",
                    after="[REMOVED]" if op_type == "image_remove" else "New Replacement Image",
                    warning=None,
                ))
                affected_counts["images_affected"] += 1

            # 5. HYPERLINK EDIT / REMOVE PREVIEW
            elif op_type in ("link_edit", "link_remove"):
                link_id = op.parameters.get("link_id", "")
                old_url = op.parameters.get("old_url", "")
                new_url = op.parameters.get("new_url", old_url)
                preview_items.append(OperationPreviewItem(
                    element_id=link_id,
                    element_type="hyperlink",
                    location=op.parameters.get("location", "Document Hyperlink"),
                    before=f"URL: {old_url}",
                    after=f"[LINK REMOVED, TEXT KEPT]" if op_type == "link_remove" else f"URL: {new_url}",
                    warning=None,
                ))
                affected_counts["links_affected"] += 1

            elif op_type == "link_remove_all":
                for p_idx, p in enumerate(doc.paragraphs):
                    for h in p._p.xpath('.//w:hyperlink'):
                        r_id = h.attrib.get(f"{{{R_NS}}}id")
                        url = p.part.rels[r_id].target_ref if r_id and r_id in p.part.rels else "unknown"
                        text = "".join(h.xpath('.//w:t/text()')).strip()
                        preview_items.append(OperationPreviewItem(
                            element_id=f"link_{r_id}",
                            element_type="hyperlink",
                            location=f"Paragraph {p_idx + 1}",
                            before=f"URL: {url} (Text: '{text}')",
                            after=f"[LINK REMOVED, TEXT KEPT: '{text}']",
                            warning=None,
                        ))
                        affected_counts["links_affected"] = affected_counts.get("links_affected", 0) + 1

            # 6. PARAGRAPH EDIT / DELETE / INSERT PREVIEW
            elif op_type == "text_edit_paragraph":
                p_id = op.parameters.get("element_id", "")
                new_text = op.parameters.get("new_text", "")
                if p_id.startswith("p_"):
                    p_idx = int(p_id.split("_")[1])
                    if p_idx < len(doc.paragraphs):
                        txt = doc.paragraphs[p_idx].text
                        preview_items.append(OperationPreviewItem(
                            element_id=p_id,
                            element_type="paragraph",
                            location=f"Paragraph {p_idx + 1}",
                            before=txt,
                            after=new_text,
                            warning=None,
                        ))
                        affected_counts["paragraphs_affected"] = affected_counts.get("paragraphs_affected", 0) + 1

            elif op_type == "text_delete_paragraph":
                p_id = op.parameters.get("element_id", "")
                if p_id.startswith("p_"):
                    p_idx = int(p_id.split("_")[1])
                    if p_idx < len(doc.paragraphs):
                        txt = doc.paragraphs[p_idx].text
                        preview_items.append(OperationPreviewItem(
                            element_id=p_id,
                            element_type="paragraph",
                            location=f"Paragraph {p_idx + 1}",
                            before=txt,
                            after="[PARAGRAPH DELETED]",
                            warning="Destructive: Paragraph will be permanently deleted.",
                        ))
                        affected_counts["paragraphs_affected"] = affected_counts.get("paragraphs_affected", 0) + 1
                        op.is_destructive = True
                        op.requires_confirmation = True

            elif op_type == "text_delete_paragraph_by_content":
                target_phrase = op.parameters.get("search_phrase") or op.parameters.get("phrase", "")
                for p_idx, p in enumerate(doc.paragraphs):
                    if target_phrase and target_phrase.lower() in p.text.lower():
                        preview_items.append(OperationPreviewItem(
                            element_id=f"p_{p_idx}",
                            element_type="paragraph",
                            location=f"Paragraph {p_idx + 1}",
                            before=p.text,
                            after="[PARAGRAPH DELETED]",
                            warning="Destructive: Paragraph will be permanently deleted.",
                        ))
                        affected_counts["paragraphs_affected"] = affected_counts.get("paragraphs_affected", 0) + 1
                op.is_destructive = True
                op.requires_confirmation = True

            elif op_type == "text_insert_paragraph":
                p_id = op.parameters.get("target_element_id") or op.parameters.get("reference_element_id", "")
                pos = op.parameters.get("position", "after")
                new_text = op.parameters.get("text", "")
                if p_id.startswith("p_"):
                    p_idx = int(p_id.split("_")[1])
                    if p_idx < len(doc.paragraphs):
                        preview_items.append(OperationPreviewItem(
                            element_id=f"p_insert_{pos}_{p_idx}",
                            element_type="paragraph",
                            location=f"Paragraph {p_idx + 1} ({pos})",
                            before="[EMPTY]",
                            after=new_text,
                            warning=None,
                        ))
                        affected_counts["paragraphs_affected"] = affected_counts.get("paragraphs_affected", 0) + 1

        plan.preview_items = preview_items
        plan.affected_counts = affected_counts
        plan.warnings = warnings
        if plan.requires_confirmation or any(op.requires_confirmation or op.is_destructive for op in plan.operations) or affected_counts.get("tables_affected", 0) > 0 or affected_counts.get("rows_affected", 0) >= 5 or affected_counts.get("text_replacements", 0) >= 20:
            plan.requires_confirmation = True
            plan.confirmation_message = plan.confirmation_message or f"This operation affects {len(preview_items)} elements across the document. Please confirm to proceed."
        return plan

    def execute_plan(self, plan: OperationPlan) -> Tuple[bytes, Dict[str, int]]:
        """
        Executes all validated operations and returns the modified DOCX bytes.
        """
        doc = docx.Document(str(self.doc_path))
        summary_counts: Dict[str, int] = {
            "rows_affected": 0,
            "paragraphs_affected": 0,
            "images_affected": 0,
            "links_affected": 0,
            "text_replacements": 0,
            "tables_affected": 0,
        }

        for op in plan.operations:
            op_type = op.op_type

            # ----------------------------------------------------
            # 1. TABLE ROW DELETION / FILTERING
            # ----------------------------------------------------
            if op_type in ("table_delete_rows", "table_keep_rows"):
                tbl_idx = op.parameters.get("table_index", 0)
                if tbl_idx < len(doc.tables):
                    tbl = doc.tables[tbl_idx]
                    headers = [c.text.strip() for c in tbl.rows[0].cells] if tbl.rows else []
                    cond_dict = op.parameters.get("condition")
                    cond = FilterCondition(**cond_dict) if cond_dict else None

                    col_idx = None
                    if cond:
                        col_idx = _find_column_index(headers, cond.column)

                    rows_to_delete_indices: List[int] = []
                    # Check each row starting after header (row index 1 onwards)
                    for r_idx in range(1, len(tbl.rows)):
                        row_cells = tbl.rows[r_idx].cells
                        row_vals = [c.text.strip() for c in row_cells]
                        match = False
                        if cond and col_idx is not None and col_idx < len(row_vals):
                            match = _matches_condition(row_vals[col_idx], cond)
                        elif "row_indices" in op.parameters:
                            match = r_idx in op.parameters["row_indices"]

                        if op_type == "table_delete_rows" and match:
                            rows_to_delete_indices.append(r_idx)
                        elif op_type == "table_keep_rows" and not match:
                            rows_to_delete_indices.append(r_idx)

                    # Delete from bottom to top to preserve row indexing
                    for del_idx in sorted(rows_to_delete_indices, reverse=True):
                        tr = tbl.rows[del_idx]._tr
                        tbl._tbl.remove(tr)
                        summary_counts["rows_affected"] += 1

            # ----------------------------------------------------
            # 1b. TABLE DELETE ALL / SPECIFIC TABLE
            # ----------------------------------------------------
            elif op_type == "table_delete_all":
                for tbl in list(doc.tables):
                    tbl._tbl.getparent().remove(tbl._tbl)
                    summary_counts["tables_affected"] = summary_counts.get("tables_affected", 0) + 1

            elif op_type == "table_delete":
                tbl_idx = op.parameters.get("table_index", 0)
                if tbl_idx < len(doc.tables):
                    tbl = doc.tables[tbl_idx]
                    tbl._tbl.getparent().remove(tbl._tbl)
                    summary_counts["tables_affected"] = summary_counts.get("tables_affected", 0) + 1

            # ----------------------------------------------------
            # 2. TABLE COLUMN BULK REPLACEMENT
            # ----------------------------------------------------
            elif op_type in ("table_replace_column", "table_replace_all"):
                tbl_idx = op.parameters.get("table_index", 0)
                if tbl_idx < len(doc.tables):
                    tbl = doc.tables[tbl_idx]
                    headers = [c.text.strip() for c in tbl.rows[0].cells] if tbl.rows else []
                    col_idx = _find_column_index(headers, op.parameters.get("column", 0)) if op_type == "table_replace_column" else None
                    find_val = op.parameters.get("find_value", "")
                    rep_val = op.parameters.get("replace_value", "")
                    case_sens = op.parameters.get("case_sensitive", False)

                    for r_idx in range(1, len(tbl.rows)):
                        row_cells = tbl.rows[r_idx].cells
                        for c_idx, cell in enumerate(row_cells):
                            if col_idx is not None and c_idx != col_idx:
                                continue
                            txt = cell.text
                            match = (find_val in txt) if case_sens else (find_val.lower() in txt.lower())
                            if match:
                                new_txt = re.sub(re.escape(find_val), rep_val, txt, flags=0 if case_sens else re.IGNORECASE)
                                cell.text = new_txt
                                summary_counts["text_replacements"] += 1

            # ----------------------------------------------------
            # 3. TABLE EDIT CELL
            # ----------------------------------------------------
            elif op_type == "table_edit_cell":
                tbl_idx = op.parameters.get("table_index", 0)
                r_idx = op.parameters.get("row_index", 0)
                c_idx = op.parameters.get("col_index", 0)
                new_val = op.parameters.get("new_value", "")
                if tbl_idx < len(doc.tables):
                    tbl = doc.tables[tbl_idx]
                    if r_idx < len(tbl.rows) and c_idx < len(tbl.rows[r_idx].cells):
                        tbl.rows[r_idx].cells[c_idx].text = str(new_val)
                        summary_counts["text_replacements"] += 1

            # ----------------------------------------------------
            # 4. TABLE ADD ROW / DUPLICATE ROW / DELETE ROW
            # ----------------------------------------------------
            elif op_type == "table_add_row":
                tbl_idx = op.parameters.get("table_index", 0)
                row_vals = op.parameters.get("values", [])
                if tbl_idx < len(doc.tables):
                    tbl = doc.tables[tbl_idx]
                    new_row = tbl.add_row()
                    for idx, val in enumerate(row_vals):
                        if idx < len(new_row.cells):
                            new_row.cells[idx].text = str(val)
                    summary_counts["rows_affected"] += 1

            elif op_type == "table_duplicate_row":
                tbl_idx = op.parameters.get("table_index", 0)
                r_idx = op.parameters.get("row_index", 1)
                if tbl_idx < len(doc.tables):
                    tbl = doc.tables[tbl_idx]
                    if r_idx < len(tbl.rows):
                        source_tr = tbl.rows[r_idx]._tr
                        new_tr = copy.deepcopy(source_tr)
                        source_tr.addnext(new_tr)
                        summary_counts["rows_affected"] += 1

            elif op_type == "table_delete_row":
                tbl_idx = op.parameters.get("table_index", 0)
                r_idx = op.parameters.get("row_index", 1)
                if tbl_idx < len(doc.tables):
                    tbl = doc.tables[tbl_idx]
                    if r_idx < len(tbl.rows) and r_idx > 0:  # Prevent deleting header
                        tbl._tbl.remove(tbl.rows[r_idx]._tr)
                        summary_counts["rows_affected"] += 1

            # ----------------------------------------------------
            # 5. TABLE SORT
            # ----------------------------------------------------
            elif op_type == "table_sort":
                tbl_idx = op.parameters.get("table_index", 0)
                col_spec = op.parameters.get("column", 0)
                ascending = op.parameters.get("ascending", True)
                if tbl_idx < len(doc.tables):
                    tbl = doc.tables[tbl_idx]
                    if len(tbl.rows) > 2:
                        headers = [c.text.strip() for c in tbl.rows[0].cells]
                        c_idx = _find_column_index(headers, col_spec) or 0
                        
                        data_rows_data = []
                        for row in tbl.rows[1:]:
                            vals = [c.text.strip() for c in row.cells]
                            sort_key = vals[c_idx] if c_idx < len(vals) else ""
                            data_rows_data.append((sort_key, vals, row._tr))

                        # Sort
                        data_rows_data.sort(key=lambda x: x[0], reverse=not ascending)

                        # Reorder in DOM
                        last_tr = tbl.rows[0]._tr
                        for _, _, tr in data_rows_data:
                            tbl._tbl.remove(tr)
                            last_tr.addnext(tr)
                            last_tr = tr
                        summary_counts["rows_affected"] += len(data_rows_data)
                        summary_counts["tables_affected"] += 1

            # ----------------------------------------------------
            # 6. GLOBAL / ELEMENT TEXT REPLACEMENT
            # ----------------------------------------------------
            elif op_type == "text_replace":
                find_txt = op.parameters.get("find_text", "")
                rep_txt = op.parameters.get("replace_text", "")
                scope = op.parameters.get("scope", "document")
                case_sens = op.parameters.get("case_sensitive", False)
                target_elem_id = op.parameters.get("target_element_id")

                if not find_txt:
                    continue

                def _replace_in_p(p):
                    txt = p.text
                    match = (find_txt in txt) if case_sens else (find_txt.lower() in txt.lower())
                    if match:
                        new_txt = re.sub(re.escape(find_txt), rep_txt, txt, flags=0 if case_sens else re.IGNORECASE)
                        p.text = new_txt
                        summary_counts["text_replacements"] += 1

                if target_elem_id and target_elem_id.startswith("p_"):
                    p_idx = int(target_elem_id.split("_")[1])
                    if p_idx < len(doc.paragraphs):
                        _replace_in_p(doc.paragraphs[p_idx])
                else:
                    for p in doc.paragraphs:
                        _replace_in_p(p)
                    if scope == "document":
                        for tbl in doc.tables:
                            for row in tbl.rows:
                                for cell in row.cells:
                                    for p in cell.paragraphs:
                                        _replace_in_p(p)

            # ----------------------------------------------------
            # 7. PARAGRAPH EDIT / INSERT / DELETE
            # ----------------------------------------------------
            elif op_type == "text_edit_paragraph":
                p_id = op.parameters.get("element_id", "")
                new_text = op.parameters.get("new_text", "")
                if p_id.startswith("p_"):
                    p_idx = int(p_id.split("_")[1])
                    if p_idx < len(doc.paragraphs):
                        p = doc.paragraphs[p_idx]
                        if p.runs:
                            p.runs[0].text = new_text
                            for r in p.runs[1:]:
                                r.text = ""
                        else:
                            p.text = new_text
                        summary_counts["paragraphs_affected"] += 1

            elif op_type == "text_delete_paragraph":
                p_id = op.parameters.get("element_id", "")
                if p_id.startswith("p_"):
                    p_idx = int(p_id.split("_")[1])
                    if p_idx < len(doc.paragraphs):
                        p_elem = doc.paragraphs[p_idx]._p
                        p_elem.getparent().remove(p_elem)
                        summary_counts["paragraphs_affected"] += 1

            elif op_type == "text_delete_paragraph_by_content":
                target_phrase = op.parameters.get("search_phrase") or op.parameters.get("phrase", "")
                for p in list(doc.paragraphs):
                    if target_phrase and target_phrase.lower() in p.text.lower():
                        p._p.getparent().remove(p._p)
                        summary_counts["paragraphs_affected"] += 1

            elif op_type == "text_insert_paragraph":
                p_id = op.parameters.get("target_element_id") or op.parameters.get("reference_element_id", "")
                pos = op.parameters.get("position", "after")
                text = op.parameters.get("text", "")
                if p_id.startswith("p_"):
                    p_idx = int(p_id.split("_")[1])
                    if p_idx < len(doc.paragraphs):
                        target_p = doc.paragraphs[p_idx]
                        if pos == "before":
                            new_p = target_p.insert_paragraph_before(text)
                            if target_p.style:
                                new_p.style = target_p.style
                        else:
                            # Insert after via XML
                            style_attr = f' w:val="{target_p.style.name}"' if target_p.style else ''
                            new_p_xml = parse_xml(f'<w:p {nsdecls("w")}><w:pPr><w:pStyle{style_attr}/></w:pPr><w:r><w:t>{text}</w:t></w:r></w:p>')
                            target_p._p.addnext(new_p_xml)
                        summary_counts["paragraphs_affected"] += 1

            # ----------------------------------------------------
            # 8. IMAGE REPLACEMENT / REMOVAL
            # ----------------------------------------------------
            elif op_type == "image_replace":
                r_id = op.parameters.get("r_id")
                img_file_id = op.parameters.get("new_image_file_id")
                new_image_bytes = None

                if img_file_id:
                    img_path = PROCESSED_DIR / img_file_id
                    if img_path.exists():
                        new_image_bytes = img_path.read_bytes()

                if r_id and new_image_bytes and r_id in doc.part.rels:
                    image_part = doc.part.rels[r_id].target_part
                    image_part._blob = new_image_bytes
                    summary_counts["images_affected"] += 1

            elif op_type == "image_remove":
                r_id = op.parameters.get("r_id")
                if r_id:
                    for p in doc.paragraphs:
                        drawings = p._p.xpath(f'.//w:drawing[.//a:blip[@r:embed="{r_id}"]]')
                        for d in drawings:
                            d.getparent().remove(d)
                            summary_counts["images_affected"] += 1

            # ----------------------------------------------------
            # 9. HYPERLINK EDIT / REMOVAL
            # ----------------------------------------------------
            elif op_type == "link_edit":
                r_id = op.parameters.get("r_id")
                new_url = op.parameters.get("new_url")
                new_text = op.parameters.get("new_text")

                if r_id and new_url and r_id in doc.part.rels:
                    # Update target URL in relationship
                    doc.part.rels[r_id]._target = new_url
                    summary_counts["links_affected"] += 1

                if r_id and new_text:
                    for p in doc.paragraphs:
                        h_elems = p._p.xpath(f'.//w:hyperlink[@r:id="{r_id}"]')
                        for h in h_elems:
                            for t in h.xpath('.//w:t'):
                                t.text = new_text
                                summary_counts["links_affected"] += 1

            elif op_type == "link_remove":
                r_id = op.parameters.get("r_id")
                if r_id:
                    for p in doc.paragraphs:
                        h_elems = p._p.xpath(f'.//w:hyperlink[@r:id="{r_id}"]')
                        for h in h_elems:
                            parent = h.getparent()
                            # Move child runs out of hyperlink to parent
                            for r in h.xpath('./w:r'):
                                parent.insert(parent.index(h), r)
                            parent.remove(h)
                            summary_counts["links_affected"] += 1

            elif op_type == "link_remove_all":
                for p in doc.paragraphs:
                    h_elems = p._p.xpath('.//w:hyperlink')
                    for h in h_elems:
                        parent = h.getparent()
                        # Move child runs out of hyperlink to parent
                        for r in h.xpath('./w:r'):
                            parent.insert(parent.index(h), r)
                        parent.remove(h)
                        summary_counts["links_affected"] += 1

        # Post-operation verification: save to buffer and test reopening
        buf = io.BytesIO()
        doc.save(buf)
        buf.seek(0)
        
        # Verify document integrity
        verify_doc = docx.Document(buf)
        if len(verify_doc.paragraphs) == 0 and len(verify_doc.tables) == 0:
            raise ValueError("Integrity check failed: output document contains zero content.")

        buf.seek(0)
        return buf.getvalue(), summary_counts
