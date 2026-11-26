import re
import uuid
from typing import List, Dict, Any, Optional, Tuple
from pathlib import Path

from backend.models.universal_schemas import (
    OperationPlan,
    UniversalOperation,
    FilterCondition,
    DocumentStructuralModel,
    TableStructure,
)
from backend.services.universal.modifier import UniversalDocumentModifier
from backend.services.universal.llm_provider import LLMCommandProvider

class UniversalAIInterpreter:
    """
    Translates natural-language editing instructions into structured, validated OperationPlans.
    Uses robust deterministic pattern matching grounded in the document's structural model,
    with an optional LLM fallback for nuanced instructions.
    """

    @classmethod
    def _clean_command(cls, text: str) -> str:
        """Strip trailing punctuation, quotes, and excess whitespace."""
        t = text.strip()
        t = re.sub(r'[\.\?\!]+$', '', t).strip()
        return t

    @classmethod
    def _resolve_target_table(
        cls,
        table_query: Optional[str],
        model: DocumentStructuralModel,
    ) -> Tuple[Optional[TableStructure], Optional[int], Optional[str]]:
        """
        Locates a table by index, location, or name (from preceding captions/headings).
        Returns (TableStructure, table_index, error_message).
        """
        if not model.tables:
            return None, None, "The document contains no tables."

        if not table_query:
            return model.tables[0], model.tables[0].table_index, None

        q = table_query.strip().lower()

        # 1. Direct match with table_id (e.g., 'tbl_0', 'tbl_1')
        for t in model.tables:
            if t.table_id.lower() == q:
                return t, t.table_index, None

        # 2. Check for numeric index: "table 1", "table 2", "1st table", etc.
        num_m = re.search(r'(?:table\s+)?#?(\d+)', q)
        if num_m and ("table" in q or q.isdigit()):
            idx = int(num_m.group(1)) - 1  # 1-based to 0-based
            if 0 <= idx < len(model.tables):
                return model.tables[idx], model.tables[idx].table_index, None

        # 3. Check table location or headers
        for t in model.tables:
            if q in t.location.lower() or t.location.lower() in q:
                return t, t.table_index, None
            for h in t.headers:
                if q in h.lower():
                    return t, t.table_index, None

        # 4. Check preceding elements for caption or title (e.g., "Student Travel Table")
        clean_q = re.sub(r'\btable\b', '', q).strip()
        for i, elem in enumerate(model.elements):
            elem_text = elem.content if isinstance(elem.content, str) else elem.label
            if clean_q and clean_q in elem_text.lower():
                for t in model.tables:
                    if t.table_id == elem.id or t.location.lower() in elem_text.lower():
                        return t, t.table_index, None
                for next_elem in model.elements[i:]:
                    if next_elem.type == "table":
                        for t in model.tables:
                            if t.table_id == next_elem.id:
                                return t, t.table_index, None

        # 5. If clean_q matches any table location or partial name
        for t in model.tables:
            if clean_q and (clean_q in t.location.lower() or any(clean_q in h.lower() for h in t.headers)):
                return t, t.table_index, None

        available_names = [f"Table {t.table_index + 1} ({', '.join(t.headers[:3])})" for t in model.tables]
        return None, None, f"Table '{table_query}' not found. Available tables: {'; '.join(available_names)}"

    @classmethod
    def _resolve_target_paragraph(
        cls,
        desc: str,
        model: DocumentStructuralModel,
    ) -> Optional[str]:
        """
        Finds a paragraph element matching a description or search words.
        Returns element_id or None.
        """
        clean_desc = desc.strip().lower()
        clean_desc = re.sub(r'\b(?:paragraph|section|text)\b', '', clean_desc).strip()

        # 1. Exact or substring match in element text
        for elem in model.elements:
            elem_text = elem.content if isinstance(elem.content, str) else ""
            if elem.type in ("paragraph", "heading") and elem_text:
                if clean_desc and clean_desc in elem_text.lower():
                    return elem.id

        # 2. Check preceding heading
        current_heading = ""
        for elem in model.elements:
            elem_text = elem.content if isinstance(elem.content, str) else ""
            if elem.type == "heading":
                current_heading = elem_text.lower()
            elif elem.type == "paragraph":
                if clean_desc and clean_desc in current_heading:
                    return elem.id

        return None

    @classmethod
    def interpret_command(
        cls,
        command: str,
        model: DocumentStructuralModel,
        doc_path: Path,
        selected_element_ids: Optional[List[str]] = None,
        target_table_id: Optional[str] = None,
    ) -> OperationPlan:
        cmd_raw = command.strip()
        cmd = cls._clean_command(cmd_raw)
        plan_id = f"plan_{uuid.uuid4().hex[:10]}"
        operations: List[UniversalOperation] = []
        warnings: List[str] = []

        # ===================================================================
        # 1. REMOVE / DELETE ALL TABLES IN THE DOCUMENT
        # ===================================================================
        if re.search(r"^(?:remove|delete|drop)\s+all\s+(?:the\s+)?tables(?:\s+in\s+(?:this|the)\s+document)?$", cmd, re.IGNORECASE):
            if not model.tables:
                warnings.append("No tables found in the document to delete.")
            else:
                op = UniversalOperation(
                    op_id=f"op_{len(operations)}",
                    op_type="table_delete_all",
                    description=f"Remove all {len(model.tables)} tables in this document",
                    target_element_ids=[t.table_id for t in model.tables],
                    parameters={},
                    is_destructive=True,
                    requires_confirmation=True,
                )
                operations.append(op)

        # ===================================================================
        # 2. REMOVE ALL HYPERLINKS (PRESERVING VISIBLE TEXT)
        # ===================================================================
        elif re.search(r"(?:remove|delete)\s+all\s+(?:hyper)?links(?:\s+from\s+(?:the|this)\s+document)?(?:\s+but\s+keep\s+(?:their\s+)?visible\s+text)?", cmd, re.IGNORECASE):
            op = UniversalOperation(
                op_id=f"op_{len(operations)}",
                op_type="link_remove_all",
                description="Remove all hyperlinks from the document while preserving display text",
                target_element_ids=[l.link_id for l in model.links],
                parameters={},
                is_destructive=False,
                requires_confirmation=False,
            )
            operations.append(op)

        # ===================================================================
        # 3. HYPERLINK URL OR DISPLAY TEXT EDITING
        # ===================================================================
        elif re.search(r"(?:change|update|set)\s+(?:the\s+)?(?:hyperlink|link)?\s*(?:url|destination)\s+(?:to|=)\s*['\"]?([^'\"]+?)['\"]?$", cmd, re.IGNORECASE) and model.links:
            new_u = re.search(r"(?:change|update|set)\s+(?:the\s+)?(?:hyperlink|link)?\s*(?:url|destination)\s+(?:to|=)\s*['\"]?([^'\"]+?)['\"]?$", cmd, re.IGNORECASE).group(1).strip()
            target_link = model.links[0]
            op = UniversalOperation(
                op_id=f"op_{len(operations)}",
                op_type="link_edit",
                description=f"Update link URL to '{new_u}' (preserving visible text '{target_link.text}')",
                target_element_ids=[target_link.link_id],
                parameters={
                    "link_id": target_link.link_id,
                    "r_id": target_link.r_id,
                    "old_url": target_link.url,
                    "new_url": new_u,
                },
            )
            operations.append(op)

        elif re.search(r"(?:change|update|set)\s+(?:the\s+)?(?:hyperlink|link)?\s*(?:display\s+text|text|anchor)\s+(?:to|=)\s*['\"]?([^'\"]+?)['\"]?$", cmd, re.IGNORECASE) and model.links:
            new_t = re.search(r"(?:change|update|set)\s+(?:the\s+)?(?:hyperlink|link)?\s*(?:display\s+text|text|anchor)\s+(?:to|=)\s*['\"]?([^'\"]+?)['\"]?$", cmd, re.IGNORECASE).group(1).strip()
            target_link = model.links[0]
            op = UniversalOperation(
                op_id=f"op_{len(operations)}",
                op_type="link_edit",
                description=f"Update link displayed text to '{new_t}' (preserving destination URL '{target_link.url}')",
                target_element_ids=[target_link.link_id],
                parameters={
                    "link_id": target_link.link_id,
                    "r_id": target_link.r_id,
                    "old_url": target_link.url,
                    "new_text": new_t,
                },
            )
            operations.append(op)

        # ===================================================================
        # 4. DELETE PARAGRAPH BY CONTENT / PHRASE
        # ===================================================================
        elif re.search(r"(?:delete|remove)\s+(?:the\s+)?paragraph\s+containing\s+(?:the\s+words?|text)?\s*[\'\"]?([^\'\"]+?)[\'\"]?$", cmd, re.IGNORECASE):
            phrase_m = re.search(r"(?:delete|remove)\s+(?:the\s+)?paragraph\s+containing\s+(?:the\s+words?|text)?\s*[\'\"]?([^\'\"]+?)[\'\"]?$", cmd, re.IGNORECASE)
            search_phrase = phrase_m.group(1).strip()
            matched_ids = [
                e.id for e in model.elements
                if e.type in ("paragraph", "heading")
                and isinstance(e.content, str)
                and search_phrase.lower() in e.content.lower()
            ]
            if not matched_ids:
                warnings.append(f"No paragraph containing '{search_phrase}' was found in the document.")
            else:
                op = UniversalOperation(
                    op_id=f"op_{len(operations)}",
                    op_type="text_delete_paragraph_by_content",
                    description=f"Delete paragraph containing '{search_phrase}'",
                    target_element_ids=matched_ids,
                    parameters={"search_phrase": search_phrase},
                    is_destructive=True,
                    requires_confirmation=True,
                )
                operations.append(op)

        # ===================================================================
        # 5. DELETE A SPECIFIC TABLE BY NAME OR NUMBER
        # ===================================================================
        elif re.search(r"^(?:delete|remove)\s+(?:the\s+)?table\s+(.+)$", cmd, re.IGNORECASE) and not re.search(r"row|column|where|place", cmd, re.IGNORECASE):
            tbl_target_name = re.search(r"^(?:delete|remove)\s+(?:the\s+)?table\s+(.+)$", cmd, re.IGNORECASE).group(1).strip()
            target_table, target_tbl_idx, err = cls._resolve_target_table(tbl_target_name, model)
            if err:
                warnings.append(err)
            else:
                op = UniversalOperation(
                    op_id=f"op_{len(operations)}",
                    op_type="table_delete",
                    description=f"Delete {target_table.location} ('{tbl_target_name}')",
                    target_element_ids=[target_table.table_id],
                    parameters={"table_index": target_tbl_idx},
                    is_destructive=True,
                    requires_confirmation=True,
                )
                operations.append(op)

        # ===================================================================
        # 6. GLOBAL DOCUMENT TEXT REPLACEMENT
        # e.g., "Replace Chennai with Madurai everywhere in this document"
        # ===================================================================
        elif re.search(r"(?:replace|change)\s+[\'\"]?([^\'\"]+?)[\'\"]?\s+(?:with|to)\s+[\'\"]?([^\'\"]+?)[\'\"]?(?:\s+(?:everywhere|across|in\s+entire|in\s+all\s+the|in\s+this)\s+(?:the\s+)?(?:document|file))+$", cmd, re.IGNORECASE):
            doc_rep_m = re.search(r"(?:replace|change)\s+[\'\"]?([^\'\"]+?)[\'\"]?\s+(?:with|to)\s+[\'\"]?([^\'\"]+?)[\'\"]?(?:\s+(?:everywhere|across|in\s+entire|in\s+all\s+the|in\s+this)\s+(?:the\s+)?(?:document|file))+$", cmd, re.IGNORECASE)
            find_v = doc_rep_m.group(1).strip()
            rep_v = doc_rep_m.group(2).strip()
            op = UniversalOperation(
                op_id=f"op_{len(operations)}",
                op_type="text_replace",
                description=f"Replace '{find_v}' with '{rep_v}' everywhere across the document",
                target_element_ids=[],
                parameters={
                    "find_text": find_v,
                    "replace_text": rep_v,
                    "scope": "document",
                    "case_sensitive": False,
                },
            )
            operations.append(op)

        # ===================================================================
        # 7. TABLE ROW DELETION / FILTERING BY CONDITION (WITH OPTIONAL SCOPED TABLE)
        # ===================================================================
        elif re.search(r"(?:delete|remove|filter\s+out)\s+(?:every\s+|all\s+)?(?:table\s+)?rows?\s+where\s+([\w\s]+?)\s*(?:is|=|equals?|==)\s*[\'\"]?([^\'\"]+?)[\'\"]?(?:\s+(?:from|in)\s+(?:the\s+)?(.+))?$", cmd, re.IGNORECASE):
            del_m = re.search(r"(?:delete|remove|filter\s+out)\s+(?:every\s+|all\s+)?(?:table\s+)?rows?\s+where\s+([\w\s]+?)\s*(?:is|=|equals?|==)\s*[\'\"]?([^\'\"]+?)[\'\"]?(?:\s+(?:from|in)\s+(?:the\s+)?(.+))?$", cmd, re.IGNORECASE)
            col_raw = del_m.group(1).strip()
            val_raw = del_m.group(2).strip()
            table_spec = del_m.group(3).strip() if del_m.group(3) else target_table_id

            target_table, target_tbl_idx, err = cls._resolve_target_table(table_spec, model)
            if err:
                warnings.append(err)
            else:
                op = UniversalOperation(
                    op_id=f"op_{len(operations)}",
                    op_type="table_delete_rows",
                    description=f"Delete rows in {target_table.location} where '{col_raw}' equals '{val_raw}'",
                    target_element_ids=[target_table.table_id],
                    parameters={
                        "table_index": target_tbl_idx,
                        "condition": {
                            "column": col_raw,
                            "operator": "equals",
                            "value": val_raw,
                            "case_sensitive": False,
                        },
                    },
                    is_destructive=True,
                    requires_confirmation=True,
                )
                operations.append(op)

        # ===================================================================
        # 8. TABLE KEEP ROWS
        # ===================================================================
        elif re.search(r"keep\s+only\s+(?:table\s+)?rows?\s+where\s+([\w\s]+?)\s*(?:is|=|equals?)\s*[\'\"]?([^\'\"]+?)[\'\"]?(?:\s+(?:from|in)\s+(?:the\s+)?(.+))?$", cmd, re.IGNORECASE):
            keep_m = re.search(r"keep\s+only\s+(?:table\s+)?rows?\s+where\s+([\w\s]+?)\s*(?:is|=|equals?)\s*[\'\"]?([^\'\"]+?)[\'\"]?(?:\s+(?:from|in)\s+(?:the\s+)?(.+))?$", cmd, re.IGNORECASE)
            col_raw = keep_m.group(1).strip()
            val_raw = keep_m.group(2).strip()
            table_spec = keep_m.group(3).strip() if keep_m.group(3) else target_table_id

            target_table, target_tbl_idx, err = cls._resolve_target_table(table_spec, model)
            if err:
                warnings.append(err)
            else:
                op = UniversalOperation(
                    op_id=f"op_{len(operations)}",
                    op_type="table_keep_rows",
                    description=f"Keep only rows in {target_table.location} where '{col_raw}' equals '{val_raw}'",
                    target_element_ids=[target_table.table_id],
                    parameters={
                        "table_index": target_tbl_idx,
                        "condition": {
                            "column": col_raw,
                            "operator": "equals",
                            "value": val_raw,
                            "case_sensitive": False,
                        },
                    },
                    is_destructive=True,
                    requires_confirmation=True,
                )
                operations.append(op)

        # ===================================================================
        # 9. SCOPED COLUMN REPLACEMENT
        # ===================================================================
        elif re.search(r"(?:replace|change)\s+[\'\"]?([^\'\"]+?)[\'\"]?\s+(?:with|to)\s+[\'\"]?([^\'\"]+?)[\'\"]?\s+(?:only\s+)?in\s+(?:the\s+)?([\w\s]+?)(?:\s+column)?(?:\s+(?:of|in)\s+(?:the\s+)?(.+))?$", cmd, re.IGNORECASE) and not any(kw in cmd.lower() for kw in ("everywhere", "in this document", "across the document", "entire document")):
            col_rep_m = re.search(r"(?:replace|change)\s+[\'\"]?([^\'\"]+?)[\'\"]?\s+(?:with|to)\s+[\'\"]?([^\'\"]+?)[\'\"]?\s+(?:only\s+)?in\s+(?:the\s+)?([\w\s]+?)(?:\s+column)?(?:\s+(?:of|in)\s+(?:the\s+)?(.+))?$", cmd, re.IGNORECASE)
            find_v = col_rep_m.group(1).strip()
            rep_v = col_rep_m.group(2).strip()
            col_raw = col_rep_m.group(3).strip()
            table_spec = col_rep_m.group(4).strip() if col_rep_m.group(4) else target_table_id

            # Avoid false positives if target is "paragraph" or "document"
            if col_raw.lower() not in ("document", "entire document", "paragraph", "overview"):
                target_table, target_tbl_idx, err = cls._resolve_target_table(table_spec, model)
                if err:
                    warnings.append(err)
                elif target_table:
                    # Validate that the column exists in target_table.headers
                    col_found = any(col_raw.lower() == h.lower() or col_raw.lower() in h.lower() for h in target_table.headers)
                    if not col_found and target_table.headers:
                        warnings.append(f"Column '{col_raw}' not found in table '{target_table.location}'. Available columns: {', '.join(target_table.headers)}")
                    else:
                        op = UniversalOperation(
                            op_id=f"op_{len(operations)}",
                            op_type="table_replace_column",
                            description=f"Replace '{find_v}' with '{rep_v}' in '{col_raw}' column of {target_table.location}",
                            target_element_ids=[target_table.table_id],
                            parameters={
                                "table_index": target_tbl_idx,
                                "column": col_raw,
                                "find_value": find_v,
                                "replace_value": rep_v,
                                "case_sensitive": False,
                            },
                        )
                        operations.append(op)

        # ===================================================================
        # 10. PARAGRAPH-SCOPED TEXT REPLACEMENT
        # ===================================================================
        elif re.search(r"(?:replace|change)\s+(?:the\s+words?|text\s+)?[\'\"]?([^\'\"]+?)[\'\"]?\s+(?:with|to)\s+[\'\"]?([^\'\"]+?)[\'\"]?\s+in\s+(?:the\s+)?(.+?\s+paragraph)$", cmd, re.IGNORECASE):
            para_rep_m = re.search(r"(?:replace|change)\s+(?:the\s+words?|text\s+)?[\'\"]?([^\'\"]+?)[\'\"]?\s+(?:with|to)\s+[\'\"]?([^\'\"]+?)[\'\"]?\s+in\s+(?:the\s+)?(.+?\s+paragraph)$", cmd, re.IGNORECASE)
            find_v = para_rep_m.group(1).strip()
            rep_v = para_rep_m.group(2).strip()
            para_desc = para_rep_m.group(3).strip()

            target_elem_id = cls._resolve_target_paragraph(para_desc, model)
            if not target_elem_id:
                warnings.append(f"Target paragraph '{para_desc}' not found in document.")
            else:
                op = UniversalOperation(
                    op_id=f"op_{len(operations)}",
                    op_type="text_replace",
                    description=f"Replace '{find_v}' with '{rep_v}' in {para_desc}",
                    target_element_ids=[target_elem_id],
                    parameters={
                        "find_text": find_v,
                        "replace_text": rep_v,
                        "scope": "element",
                        "target_element_id": target_elem_id,
                        "case_sensitive": False,
                    },
                )
                operations.append(op)

        # ===================================================================
        # 11. DUPLICATE ROW DETECTION & REMOVAL
        # ===================================================================
        elif re.search(r"(?:remove|delete|find)\s+duplicate\s+(?:records|rows)\s+(?:based\s+on|by|using)\s+([\w\s]+?)(?:\s+(?:from|in)\s+(?:the\s+)?(.+))?$", cmd, re.IGNORECASE):
            dup_m = re.search(r"(?:remove|delete|find)\s+duplicate\s+(?:records|rows)\s+(?:based\s+on|by|using)\s+([\w\s]+?)(?:\s+(?:from|in)\s+(?:the\s+)?(.+))?$", cmd, re.IGNORECASE)
            col_raw = dup_m.group(1).strip()
            table_spec = dup_m.group(2).strip() if dup_m.group(2) else target_table_id

            target_table, target_tbl_idx, err = cls._resolve_target_table(table_spec, model)
            if err:
                warnings.append(err)
            elif target_table:
                # Find column index
                col_idx = None
                for idx, h in enumerate(target_table.headers):
                    if col_raw.lower() in h.lower() or h.lower() in col_raw.lower():
                        col_idx = idx
                        break
                if col_idx is None:
                    col_idx = 0

                seen = set()
                dup_indices = []
                for r_idx, row in enumerate(target_table.rows, start=1):
                    val = row[col_idx] if col_idx < len(row) else ""
                    val_key = val.strip().lower()
                    if val_key:
                        if val_key in seen:
                            dup_indices.append(r_idx)
                        else:
                            seen.add(val_key)

                if dup_indices:
                    op = UniversalOperation(
                        op_id=f"op_{len(operations)}",
                        op_type="table_delete_rows",
                        description=f"Remove {len(dup_indices)} duplicate rows based on column '{target_table.headers[col_idx] if col_idx < len(target_table.headers) else col_raw}'",
                        target_element_ids=[target_table.table_id],
                        parameters={
                            "table_index": target_tbl_idx,
                            "row_indices": dup_indices,
                        },
                        is_destructive=True,
                        requires_confirmation=True,
                    )
                    operations.append(op)
                else:
                    warnings.append(f"No duplicate records found using '{col_raw}'.")

        # ===================================================================
        # 12. TABLE SORTING
        # ===================================================================
        elif re.search(r"sort\s+(?:this\s+table\s+)?by\s+([\w\s]+?)(?:\s+(alphabetically|ascending|descending))?$", cmd, re.IGNORECASE):
            sort_m = re.search(r"sort\s+(?:this\s+table\s+)?by\s+([\w\s]+?)(?:\s+(alphabetically|ascending|descending))?$", cmd, re.IGNORECASE)
            col_raw = sort_m.group(1).strip()
            order_raw = (sort_m.group(2) or "ascending").lower()
            asc = "desc" not in order_raw

            target_table, target_tbl_idx, err = cls._resolve_target_table(target_table_id, model)
            if err:
                warnings.append(err)
            elif target_table:
                op = UniversalOperation(
                    op_id=f"op_{len(operations)}",
                    op_type="table_sort",
                    description=f"Sort table by '{col_raw}' ({'ascending' if asc else 'descending'})",
                    target_element_ids=[target_table.table_id],
                    parameters={
                        "table_index": target_tbl_idx,
                        "column": col_raw,
                        "ascending": asc,
                    },
                )
                operations.append(op)

        # ===================================================================
        # 13. FALLBACK: TRY OPTIONAL LLM PROVIDER OR REPORT ACTIONABLE AMBIGUITY
        # ===================================================================
        if not operations and not warnings:
            # Check if command has quotes: 'X' with 'Y'
            quotes = re.findall(r"[\'\"]([^\'\"]+)[\'\"]", cmd)
            if len(quotes) >= 2 and any(kw in cmd.lower() for kw in ("replace", "change", "substitute")):
                op = UniversalOperation(
                    op_id=f"op_{len(operations)}",
                    op_type="text_replace",
                    description=f"Replace '{quotes[0]}' with '{quotes[1]}' across the document",
                    target_element_ids=[],
                    parameters={
                        "find_text": quotes[0],
                        "replace_text": quotes[1],
                        "scope": "document",
                        "case_sensitive": False,
                    },
                )
                operations.append(op)
            else:
                # Try LLM Provider if available
                llm = LLMCommandProvider()
                if llm.is_available():
                    llm_ops = llm.interpret(cmd_raw, model)
                    if llm_ops:
                        operations.extend(llm_ops)
                    else:
                        warnings.append(
                            f"Could not unambiguously determine operations for '{command}'. "
                            "Please specify the target element, table, or column explicitly."
                        )
                else:
                    warnings.append(
                        f"Unrecognized or ambiguous natural-language command: '{command}'. "
                        "Please specify an explicit operation such as 'Replace X with Y', "
                        "'Delete rows where Column is Value', 'Remove all tables', or 'Remove all hyperlinks'."
                    )

        plan = OperationPlan(
            plan_id=plan_id,
            session_id=model.session_id,
            user_instruction=command,
            operations=operations,
            warnings=warnings,
        )

        modifier = UniversalDocumentModifier(doc_path)
        return modifier.preview_plan(plan)
