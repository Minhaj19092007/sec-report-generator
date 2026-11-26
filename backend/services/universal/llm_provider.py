import os
import json
import logging
from typing import List, Dict, Any, Optional
from backend.core.config import GEMINI_API_KEY
from backend.models.universal_schemas import UniversalOperation, DocumentStructuralModel

logger = logging.getLogger(__name__)

class LLMCommandProvider:
    """
    Optional LLM integration for interpreting complex natural-language document commands.
    Uses Google Gemini (gemini-2.5-flash) via official google.genai SDK.
    Gracefully falls back to deterministic interpretation if GEMINI_API_KEY is not set or network fails.
    """

    def __init__(self, api_key: Optional[str] = None):
        self.api_key = api_key if api_key is not None else GEMINI_API_KEY

    def is_available(self) -> bool:
        """Returns True only if an API key is configured."""
        return bool(self.api_key and self.api_key.strip())

    def interpret(
        self,
        command: str,
        model: DocumentStructuralModel,
    ) -> Optional[List[UniversalOperation]]:
        """
        Attempt to interpret the user command into a list of UniversalOperation using Gemini.
        Returns None if LLM is unavailable or an error occurs, triggering deterministic fallback.
        """
        if not self.is_available():
            logger.info("Gemini LLM Provider is not configured (GEMINI_API_KEY not set). Falling back to deterministic parsing.")
            return None

        try:
            from google import genai
            from google.genai import types

            client = genai.Client(api_key=self.api_key)

            # Build document context summary (names of tables, columns, sample paragraphs)
            tables_summary = []
            for t in model.tables:
                tables_summary.append({
                    "table_id": t.table_id,
                    "table_index": t.table_index,
                    "location": t.location,
                    "headers": t.headers,
                    "row_count": len(t.rows),
                })

            sample_paragraphs = []
            for elem in model.elements[:20]:
                if elem.element_type in ("paragraph", "heading"):
                    sample_paragraphs.append({
                        "id": elem.id,
                        "type": elem.element_type,
                        "text": elem.text[:120] if elem.text else "",
                    })

            system_instruction = (
                "You are an expert document automation assistant. Your job is to convert natural language "
                "instructions for modifying a Word (.docx) document into a precise JSON array of operations. "
                "Available operation types:\n"
                "- 'table_delete_all': parameters={}\n"
                "- 'table_delete': parameters={'table_index': int}\n"
                "- 'table_delete_rows': parameters={'table_index': int, 'condition': {'column': str, 'operator': 'equals', 'value': str, 'case_sensitive': bool}}\n"
                "- 'table_keep_rows': parameters={'table_index': int, 'condition': {'column': str, 'operator': 'equals', 'value': str, 'case_sensitive': bool}}\n"
                "- 'table_replace_column': parameters={'table_index': int, 'column': str, 'find_value': str, 'replace_value': str, 'case_sensitive': bool}\n"
                "- 'text_replace': parameters={'find_text': str, 'replace_text': str, 'scope': 'document' or 'element', 'target_element_id': str (optional), 'case_sensitive': bool}\n"
                "- 'text_edit_paragraph': parameters={'element_id': str, 'new_text': str}\n"
                "- 'text_delete_paragraph': parameters={'element_id': str}\n"
                "- 'text_delete_paragraph_by_content': parameters={'search_phrase': str}\n"
                "- 'text_insert_paragraph': parameters={'reference_element_id': str, 'position': 'before' or 'after', 'text': str}\n"
                "- 'link_remove_all': parameters={}\n"
                "- 'link_remove': parameters={'link_id': str, 'r_id': str}\n\n"
                "Return ONLY a valid JSON array of operation objects. Each object must have: "
                "'op_type' (str), 'description' (str), 'parameters' (dict), 'is_destructive' (bool), 'requires_confirmation' (bool)."
            )

            prompt = (
                f"Document tables: {json.dumps(tables_summary)}\n"
                f"Document paragraphs excerpt: {json.dumps(sample_paragraphs)}\n"
                f"User command: {command}\n\n"
                "Provide the JSON array of operations:"
            )

            response = client.models.generate_content(
                model="gemini-2.5-flash",
                contents=prompt,
                config=types.GenerateContentConfig(
                    system_instruction=system_instruction,
                    response_mime_type="application/json",
                    temperature=0.0,
                ),
            )

            resp_text = response.text.strip() if response and response.text else ""
            if not resp_text:
                return None

            raw_ops = json.loads(resp_text)
            if not isinstance(raw_ops, list):
                return None

            operations = []
            for idx, item in enumerate(raw_ops):
                if not isinstance(item, dict):
                    continue
                op = UniversalOperation(
                    op_id=f"llm_op_{idx}",
                    op_type=item.get("op_type", "text_replace"),
                    description=item.get("description", f"AI generated operation {idx + 1}"),
                    target_element_ids=item.get("target_element_ids", []),
                    parameters=item.get("parameters", {}),
                    is_destructive=bool(item.get("is_destructive", False)),
                    requires_confirmation=bool(item.get("requires_confirmation", False)),
                )
                operations.append(op)

            return operations if operations else None

        except Exception as e:
            # Gracefully handle any network, authentication, or parsing errors without leaking sensitive data
            logger.warning("LLM Command Provider encountered an error; falling back to deterministic parser: %s", type(e).__name__)
            return None
