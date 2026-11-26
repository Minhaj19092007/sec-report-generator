import re
import os
from typing import List, Dict, Any, Optional, Tuple
from pathlib import Path

from backend.models.schemas import (
    ExtractedSegment,
    DocumentElement,
    ExtractionDiagnostics,
)
from backend.services.extractor import clean_text_preserve_tabs, normalize_text_for_search

FIELD_DEFINITIONS: List[Dict[str, Any]] = [
    {
        "id": "event_title",
        "category": "EVENT_DETAILS",
        "label": "1. Title of the Event",
        "replacement_type": "text",
        "aliases": [
            r"title\s+of\s+(?:the\s+)?event",
            r"event\s+title",
            r"name\s+of\s+(?:the\s+)?event",
            r"program(?:me)?\s+title",
            r"workshop\s+title",
            r"seminar\s+title",
            r"symposium\s+title",
            r"conclave\s+title",
            r"conference\s+title",
            r"topic",
        ],
    },
    {
        "id": "resource_person_ref",
        "category": "EVENT_DETAILS",
        "label": "2. Resource Person",
        "replacement_type": "text",
        "aliases": [
            r"resource\s+person(?:s)?",
            r"speaker(?:s)?",
            r"chief\s+guest(?:s)?",
            r"trainer(?:s)?",
            r"guest\s+speaker(?:s)?",
            r"expert(?:s)?",
        ],
    },
    {
        "id": "event_date",
        "category": "EVENT_DETAILS",
        "label": "3. Event Date",
        "replacement_type": "date",
        "aliases": [
            r"event\s+date",
            r"date\s+of\s+(?:the\s+)?event",
            r"date\s+of\s+conduct",
            r"conducted\s+on",
            r"held\s+on",
        ],
    },
    {
        "id": "num_days",
        "category": "EVENT_DETAILS",
        "label": "4. No of Days",
        "replacement_type": "text",
        "aliases": [
            r"no(?:\.|\s+)?of\s+days",
            r"number\s+of\s+days",
            r"duration",
            r"period\s+of\s+event",
            r"total\s+days",
        ],
    },
    {
        "id": "event_coordinator",
        "category": "EVENT_DETAILS",
        "label": "5. Event Coordinator",
        "replacement_type": "text",
        "aliases": [
            r"event\s+coordinator(?:s)?",
            r"coordinator(?:s)?",
            r"convenor(?:s)?",
            r"convener(?:s)?",
            r"faculty\s+coordinator(?:s)?",
            r"organizing\s+secretary",
        ],
    },
    {
        "id": "program_type",
        "category": "EVENT_DETAILS",
        "label": "6. Program Type",
        "replacement_type": "text",
        "aliases": [
            r"program(?:me)?\s+type",
            r"type\s+of\s+(?:the\s+)?program(?:me)?",
            r"nature\s+of\s+(?:the\s+)?event",
            r"event\s+type",
        ],
    },
    {
        "id": "annexure_ii_brochure",
        "category": "EVENT_DETAILS",
        "label": "7. Boucher / Brochure",
        "replacement_type": "image",
        "aliases": [
            r"boucher",
            r"brochure",
            r"invitation(?:\s+card)?",
            r"flyer",
            r"event\s+poster",
            r"pamphlet",
        ],
    },
    {
        "id": "annexure_iii_participants",
        "category": "EVENT_DETAILS",
        "label": "8. List of Participants",
        "replacement_type": "table",
        "aliases": [
            r"list\s+of\s+participants",
            r"participants?\s+list",
            r"registered\s+participants",
            r"attendees?\s+list",
            r"participants?\s+details",
        ],
    },
    {
        "id": "annexure_iv_photo_1",
        "category": "EVENT_DETAILS",
        "label": "9. Photographs",
        "replacement_type": "image",
        "aliases": [
            r"photographs?",
            r"photos?",
            r"event\s+photos?",
            r"geo[\s-]?tagged\s+photos?",
            r"event\s+photographs?",
        ],
    },
    {
        "id": "annexure_v_feedback",
        "category": "EVENT_DETAILS",
        "label": "10. Participants Feedback",
        "replacement_type": "table",
        "aliases": [
            r"participants?\s+feedback",
            r"feedback\s+report",
            r"feedback\s+summary",
            r"student\s+feedback",
            r"feedback",
        ],
    },
    {
        "id": "annexure_vi_drive_link",
        "category": "EVENT_DETAILS",
        "label": "11. Video & Photos Drive Link",
        "replacement_type": "url",
        "aliases": [
            r"video\s*&\s*photos\s+drive\s+link",
            r"drive\s+link",
            r"photo(?:s)?\s*(&|and)?\s*video(?:s)?\s+link",
            r"google\s+drive\s+link",
            r"drive\s+folder(?:\s+link)?",
            r"video\s+link",
        ],
    },
    {
        "id": "annexure_vii_description",
        "category": "EVENT_DETAILS",
        "label": "12. SDG Covered & PO's",
        "replacement_type": "textarea",
        "aliases": [
            r"sdg\s+covered\s*(&|and)?\s*po['’]?s",
            r"sdg\s+goals?",
            r"sustainable\s+development\s+goals?",
            r"po['’]?s\s+covered",
            r"program\s+outcomes",
            r"sdg\s+mapping",
        ],
    },
]


def match_field_definition(label_text: str) -> Optional[Dict[str, Any]]:
    """Match a normalized label string against known field definitions."""
    norm = normalize_text_for_search(label_text).lower()
    norm = re.sub(r'^\d+\s*[\.\)]\s*', '', norm)
    norm = norm.strip(':-\t ')

    # Pass 1: Exact full match
    for fdef in FIELD_DEFINITIONS:
        for alias in fdef["aliases"]:
            if re.fullmatch(alias, norm, re.IGNORECASE):
                return fdef

    # Pass 2: Length-descending partial search
    sorted_defs = []
    for fdef in FIELD_DEFINITIONS:
        for alias in fdef["aliases"]:
            sorted_defs.append((len(alias), alias, fdef))
    sorted_defs.sort(key=lambda x: x[0], reverse=True)

    for _, alias, fdef in sorted_defs:
        if re.search(r'\b' + alias + r'\b', norm, re.IGNORECASE):
            return fdef

    return None


class SemanticInterpretationResult:
    def __init__(
        self,
        document_category: str,
        classified_elements: List[DocumentElement],
        unclassified_elements: List[DocumentElement],
        categories: List[str],
        confidence_summary: str,
    ):
        self.document_category = document_category
        self.classified_elements = classified_elements
        self.unclassified_elements = unclassified_elements
        self.categories = categories
        self.confidence_summary = confidence_summary


class AIUnderstandingEngine:
    """
    AI Document Understanding Subsystem.
    Consumes extracted segments and structural metadata from DocumentExtractor.
    Provides provider-independent interpretation, with a robust deterministic fallback
    that never fabricates missing content or overwrites documents without approval.
    """

    def __init__(self, api_key: Optional[str] = None):
        self.api_key = api_key or os.environ.get("DOCUMENT_AI_API_KEY")

    def interpret(
        self,
        segments: List[ExtractedSegment],
        diagnostics: ExtractionDiagnostics,
        rel_images: Dict[str, bytes],
        rel_thumbnails: Dict[str, str],
        rel_meta: Dict[str, Dict[str, Any]],
        doc_tables_data: Optional[Dict[int, List[List[str]]]] = None,
    ) -> SemanticInterpretationResult:
        """
        Classifies extracted content into:
        1. Classified Elements (View B - AI-Organised Content)
        2. Unclassified Elements (Needs Review)
        """
        full_text = " ".join([s.normalized_text for s in segments if not s.is_empty])
        doc_category = self._detect_document_category(segments, full_text)

        if doc_category == "ACADEMIC_COURSEWORK":
            return self._interpret_coursework(segments, full_text, rel_thumbnails, rel_meta)
        elif doc_category == "GENERIC_DOCUMENT":
            return self._interpret_generic_document(segments, full_text, rel_thumbnails, rel_meta)
        else:
            return self._interpret_event_report(segments, full_text, rel_images, rel_thumbnails, rel_meta, doc_tables_data)

    def _detect_document_category(self, segments: List[ExtractedSegment], full_text: str) -> str:
        text_lower = full_text.lower()

        coursework_signals = 0
        if re.search(r"\bsub(?:ject)?\s*code\b|\bsub(?:ject)?\s*name\b", text_lower):
            coursework_signals += 1
        if re.search(r"find\s+the\s+complement|convert\s+the\s+following|boolean\s+expression|truth\s+table", text_lower):
            coursework_signals += 1
        if re.search(r"\bassignment\b|\bhomework\b|\bunit\s*test\b|\bquestion\s*paper\b|\bquiz\b|\bactivity\b", text_lower):
            coursework_signals += 1
        if re.search(r"^\s*\d+\.\s*(?:find|calculate|convert|simplify|evaluate|explain|derive)\b", text_lower, re.MULTILINE):
            coursework_signals += 1

        event_signals = 0
        if re.search(r"title\s+of\s+(?:the\s+)?event|event\s+title", text_lower):
            event_signals += 2
        if re.search(r"event\s+coordinator|convenor|convener|organizing\s+secretary", text_lower):
            event_signals += 2
        if re.search(r"resource\s+person|chief\s+guest|guest\s+speaker", text_lower):
            event_signals += 2
        if re.search(r"event\s+(?:[\w\-]+\s+)?report|workshop\s+report|seminar\s+report|symposium\s+report|conference\s+report|event\s+details", text_lower):
            event_signals += 2
        if re.search(r"list\s+of\s+participants|participants?\s+feedback", text_lower):
            event_signals += 1
        if re.search(r"\bannexure\s*[-–:]?\s*[ivx1-7]", text_lower):
            event_signals += 1
        if re.search(r"video\s*&\s*photos\s+drive\s+link|drive\s+link|boucher|brochure", text_lower):
            event_signals += 1

        if coursework_signals >= 2 and event_signals < 2:
            return "ACADEMIC_COURSEWORK"
        elif event_signals >= 2:
            return "EVENT_REPORT"
        elif coursework_signals >= 1 and event_signals == 0:
            return "ACADEMIC_COURSEWORK"
        else:
            return "EVENT_REPORT" if event_signals >= 1 else "GENERIC_DOCUMENT"

    def _interpret_event_report(
        self,
        segments: List[ExtractedSegment],
        full_text: str,
        rel_images: Dict[str, bytes],
        rel_thumbnails: Dict[str, str],
        rel_meta: Dict[str, Dict[str, Any]],
        doc_tables_data: Optional[Dict[int, List[List[str]]]] = None,
    ) -> SemanticInterpretationResult:
        classified: List[DocumentElement] = []
        unclassified: List[DocumentElement] = []
        handled_segment_ids: Set[str] = set()
        detected_field_ids: Set[str] = set()

        # 1. Institutional Branding & Logos
        header_images = []
        for r_id in rel_images.keys():
            # If image is before any annexure or in top segments
            if len(header_images) < 2:
                header_images.append(r_id)

        if header_images:
            r0 = header_images[0]
            classified.append(DocumentElement(
                id="cover_logo_first",
                category="DOCUMENT_BRANDING",
                label="First-page Header Logo / Banner",
                current_value="Header Logo Banner",
                current_thumbnail=rel_thumbnails.get(r0),
                location="Cover Banner",
                element_ref={"type": "image", "rId": r0},
                replacement_type="image",
                is_editable=True,
                confidence="high",
                confidence_reason="Detected primary banner logo.",
                image_metadata={**rel_meta.get(r0, {}), "is_first_logo": True},
            ))
            if len(header_images) > 1:
                r1 = header_images[1]
                classified.append(DocumentElement(
                    id="cover_logo_sec",
                    category="DOCUMENT_BRANDING",
                    label="Institution Sub-Logo",
                    current_value="Institution Logo",
                    current_thumbnail=rel_thumbnails.get(r1),
                    location="Cover Sub-Logo",
                    element_ref={"type": "image", "rId": r1},
                    replacement_type="image",
                    is_editable=True,
                    confidence="high",
                    confidence_reason="Detected institutional sub-logo.",
                    image_metadata=rel_meta.get(r1, {}),
                ))

        # 2. Cover Page metadata (Institution name, academic year, organized by)
        for s in segments:
            if s.source_location.part_type in ("header", "body") and s.source_location.paragraph_index is not None and s.source_location.paragraph_index < 35:
                txt = s.normalized_text
                if not txt:
                    continue

                if re.search(r"COLLEGE|UNIVERSITY|INSTITUTE|ACADEMY|SAVEETHA", txt, re.IGNORECASE) and "institution_name" not in detected_field_ids:
                    detected_field_ids.add("institution_name")
                    handled_segment_ids.add(s.segment_id)
                    classified.append(DocumentElement(
                        id="institution_name",
                        category="COVER_PAGE",
                        label="Institution Name",
                        current_value=s.raw_text,
                        location=s.source_location.readable_location,
                        element_ref={
                            "type": "header_paragraph" if s.source_location.part_type == "header" else "paragraph",
                            "indices": [s.source_location.paragraph_index],
                            "section_index": s.source_location.section_index,
                            "paragraph_index": s.source_location.paragraph_index,
                        },
                        replacement_type="text",
                        is_editable=True,
                        confidence="high",
                        confidence_reason="Matched institution banner heading.",
                        source_segment_id=s.segment_id,
                        source_location=s.source_location,
                    ))

                elif re.search(r"\d{4}\s*[-–]\s*\d{4}.*SEMESTER|ODD\s*SEMESTER|EVEN\s*SEMESTER", txt, re.IGNORECASE) and "academic_year" not in detected_field_ids:
                    detected_field_ids.add("academic_year")
                    handled_segment_ids.add(s.segment_id)
                    classified.append(DocumentElement(
                        id="academic_year",
                        category="COVER_PAGE",
                        label="Academic Year & Semester",
                        current_value=s.raw_text,
                        location=s.source_location.readable_location,
                        element_ref={"type": "paragraph", "indices": [s.source_location.paragraph_index]},
                        replacement_type="text",
                        is_editable=True,
                        confidence="high",
                        confidence_reason="Matched academic session pattern.",
                        source_segment_id=s.segment_id,
                        source_location=s.source_location,
                    ))

                elif re.search(r"^Organized\s+by", txt, re.IGNORECASE) and "organized_by" not in detected_field_ids:
                    detected_field_ids.add("organized_by")
                    handled_segment_ids.add(s.segment_id)
                    classified.append(DocumentElement(
                        id="organized_by",
                        category="COVER_PAGE",
                        label="Organized By Label",
                        current_value=s.raw_text,
                        location=s.source_location.readable_location,
                        element_ref={"type": "paragraph", "indices": [s.source_location.paragraph_index]},
                        replacement_type="text",
                        is_editable=True,
                        confidence="high",
                        confidence_reason="Matched 'Organized by' label.",
                        source_segment_id=s.segment_id,
                        source_location=s.source_location,
                    ))

        # 3. Key-Value and Delimited Event Fields
        for s_idx, s in enumerate(segments):
            if s.segment_id in handled_segment_ids or s.is_empty:
                continue

            clean_text = clean_text_preserve_tabs(s.raw_text)
            matched_field = False
            label_part = ""
            val_part = ""
            label_runs_count = 1

            # Delimiter match
            m = re.match(r"^([A-Za-z0-9\s/&.'’\-]+?)(?:[\s\t]*[:\-–—][\s\t]*|\t+)(.*)$", clean_text)
            if m:
                cand_label = m.group(1).strip()
                cand_val = m.group(2).strip()
                if not re.match(r"^(?:ANNEXURE|APPENDIX|SECTION)\b", cand_label, re.IGNORECASE):
                    label_part = cand_label
                    val_part = cand_val
                    matched_field = True
                    curr_len = 0
                    sep_end = len(cand_label)
                    for r_i, r in enumerate(s.runs):
                        curr_len += len(r.get("text", ""))
                        if curr_len >= sep_end:
                            label_runs_count = r_i + 1
                            break

            # Bold transition match if no delimiter
            if not matched_field and len(s.runs) >= 2:
                if s.runs[0].get("is_bold") and not s.runs[-1].get("is_bold"):
                    trans_idx = next((i for i, r in enumerate(s.runs) if not r.get("is_bold")), 1)
                    t_lbl = "".join(r.get("text", "") for r in s.runs[:trans_idx]).strip()
                    t_val = "".join(r.get("text", "") for r in s.runs[trans_idx:]).strip()
                    t_lbl_clean = re.sub(r'[:\-–—\t ]+$', '', t_lbl).strip()
                    if match_field_definition(t_lbl_clean) or (len(t_lbl_clean.split()) <= 4 and s_idx < 40):
                        label_part = t_lbl_clean
                        val_part = t_val
                        label_runs_count = trans_idx
                        matched_field = True

            if matched_field and label_part:
                fdef = match_field_definition(label_part)
                if fdef and fdef["id"] not in detected_field_ids:
                    f_id = fdef["id"]
                    detected_field_ids.add(f_id)
                    handled_segment_ids.add(s.segment_id)

                    # Multi-paragraph continuation for Title
                    val = val_part
                    indices = [s.source_location.paragraph_index or 0]
                    if f_id == "event_title" and s_idx + 1 < len(segments):
                        next_s = segments[s_idx + 1]
                        if not next_s.is_empty and not re.match(r"^([A-Za-z0-9\s/&.'’\-]+?)\s*[:\t\-]", next_s.raw_text):
                            if len(val.split()) < 5:
                                val = f"{val} {next_s.raw_text.strip()}".strip()
                                handled_segment_ids.add(next_s.segment_id)
                                if next_s.source_location.paragraph_index is not None:
                                    indices.append(next_s.source_location.paragraph_index)

                    rep_type = "url" if s.formatting.is_hyperlink else fdef["replacement_type"]
                    classified.append(DocumentElement(
                        id=f_id,
                        category=fdef["category"],
                        label=fdef["label"],
                        current_value=val,
                        location=s.source_location.readable_location,
                        element_ref={
                            "type": "field_paragraph",
                            "indices": indices,
                            "prefix": f"{label_part}: ",
                            "label_runs_count": label_runs_count,
                            "is_hyperlink": s.formatting.is_hyperlink,
                            "hyperlink_r_id": s.formatting.hyperlink_r_id,
                        },
                        replacement_type=rep_type,
                        is_editable=True,
                        confidence="high" if val else "low",
                        confidence_reason=f"Matched field label '{label_part}'.",
                        formatting_metadata=s.formatting.model_dump(),
                        source_segment_id=s.segment_id,
                        source_location=s.source_location,
                    ))

        # 4. Annexures / Structured Tables
        if doc_tables_data:
            for t_idx, t_data in doc_tables_data.items():
                if not t_data:
                    continue
                headers = [str(c).upper() for c in t_data[0]]

                # Feedback table
                if any("FEEDBACK" in h or "RATING" in h or "REMARK" in h for h in headers) and "annexure_v_feedback" not in detected_field_ids:
                    detected_field_ids.add("annexure_v_feedback")
                    classified.append(DocumentElement(
                        id="annexure_v_feedback",
                        category="EVENT_DETAILS",
                        label="10. Participants Feedback",
                        current_value=t_data,
                        location=f"Table {t_idx+1}",
                        element_ref={"type": "table", "index": t_idx},
                        replacement_type="table",
                        is_editable=True,
                        confidence="high",
                        confidence_reason="Detected feedback evaluation table.",
                        table_metadata={"headers": t_data[0], "row_count": len(t_data) - 1, "col_count": len(t_data[0])},
                    ))

                # Participants table
                elif any("PARTICIPANT" in h or "REGISTER" in h or "ROLL" in h for h in headers) and "annexure_iii_participants" not in detected_field_ids:
                    detected_field_ids.add("annexure_iii_participants")
                    classified.append(DocumentElement(
                        id="annexure_iii_participants",
                        category="EVENT_DETAILS",
                        label="8. List of Participants",
                        current_value=t_data,
                        location=f"Table {t_idx+1}",
                        element_ref={"type": "table", "index": t_idx},
                        replacement_type="table",
                        is_editable=True,
                        confidence="high",
                        confidence_reason="Detected participant roster table.",
                        table_metadata={"headers": t_data[0], "row_count": len(t_data) - 1, "col_count": len(t_data[0])},
                    ))

                # Resource person profile table
                elif any("RESOURCE" in h or "SPEAKER" in h or "DESIGNATION" in h for h in headers) and "annexure_i_resource_person" not in detected_field_ids:
                    detected_field_ids.add("annexure_i_resource_person")
                    classified.append(DocumentElement(
                        id="annexure_i_resource_person",
                        category="ANNEXURE_I",
                        label="Resource Person Profile Table",
                        current_value=t_data,
                        location=f"Table {t_idx+1}",
                        element_ref={"type": "table", "index": t_idx},
                        replacement_type="table",
                        is_editable=True,
                        confidence="high",
                        confidence_reason="Detected resource person profile table.",
                        table_metadata={"headers": t_data[0], "row_count": len(t_data) - 1, "col_count": len(t_data[0])},
                    ))

        # 5. ALL REMAINING TEXT-BEARING SEGMENTS BECOME "UNCLASSIFIED / NEEDS REVIEW"
        for s in segments:
            if s.is_empty or s.segment_id in handled_segment_ids:
                continue

            # Group unclassified segments into meaningful narrative units
            unclassified.append(DocumentElement(
                id=f"unclassified_{s.segment_id}",
                category="UNCLASSIFIED_REVIEW",
                label=f"Content: {s.source_location.readable_location}",
                current_value=s.raw_text,
                location=s.source_location.readable_location,
                element_ref={
                    "type": "paragraph" if s.source_location.part_type == "body" else s.source_location.part_type + "_paragraph",
                    "indices": [s.source_location.paragraph_index or 0],
                    "segment_id": s.segment_id,
                },
                replacement_type="textarea" if len(s.raw_text) > 80 else "text",
                is_editable=True,
                confidence="Needs confirmation",
                confidence_reason=f"Extracted narrative content from {s.source_location.readable_location}.",
                source_segment_id=s.segment_id,
                source_location=s.source_location,
                formatting_metadata=s.formatting.model_dump(),
            ))

        category_order = [
            "DOCUMENT_BRANDING",
            "COVER_PAGE",
            "EVENT_DETAILS",
            "ANNEXURE_I",
            "ANNEXURE_II",
            "ANNEXURE_III",
            "ANNEXURE_IV",
            "ANNEXURE_V",
            "ANNEXURE_VI",
            "ANNEXURE_VII",
            "UNCLASSIFIED_REVIEW",
        ]
        all_cats = list(dict.fromkeys([e.category for e in classified] + [e.category for e in unclassified]))
        categories = [c for c in category_order if c in all_cats] + [c for c in all_cats if c not in category_order]

        summary = f"Event Report: {len(classified)} fields identified, {len(unclassified)} narrative items available for review."
        return SemanticInterpretationResult("EVENT_REPORT", classified, unclassified, categories, summary)

    def _interpret_coursework(
        self,
        segments: List[ExtractedSegment],
        full_text: str,
        rel_thumbnails: Dict[str, str],
        rel_meta: Dict[str, Dict[str, Any]],
    ) -> SemanticInterpretationResult:
        classified: List[DocumentElement] = []
        unclassified: List[DocumentElement] = []
        handled_segment_ids: Set[str] = set()

        for s in segments:
            txt = s.normalized_text
            if not txt:
                continue

            if re.search(r"academic\s*year|sub(?:ject)?\s*code", txt, re.IGNORECASE):
                handled_segment_ids.add(s.segment_id)
                classified.append(DocumentElement(
                    id="doc_metadata_academic_year",
                    category="DOCUMENT_METADATA",
                    label="Academic Year & Subject Code",
                    current_value=s.raw_text,
                    location=s.source_location.readable_location,
                    element_ref={"type": "paragraph", "indices": [s.source_location.paragraph_index or 0]},
                    replacement_type="text",
                    is_editable=True,
                    confidence="Needs confirmation",
                    confidence_reason="Academic coursework header.",
                    source_segment_id=s.segment_id,
                    source_location=s.source_location,
                ))
            elif re.search(r"semester|sub(?:ject)?\s*name", txt, re.IGNORECASE):
                handled_segment_ids.add(s.segment_id)
                classified.append(DocumentElement(
                    id="doc_metadata_semester",
                    category="DOCUMENT_METADATA",
                    label="Semester & Subject Name",
                    current_value=s.raw_text,
                    location=s.source_location.readable_location,
                    element_ref={"type": "paragraph", "indices": [s.source_location.paragraph_index or 0]},
                    replacement_type="text",
                    is_editable=True,
                    confidence="Needs confirmation",
                    confidence_reason="Academic coursework header.",
                    source_segment_id=s.segment_id,
                    source_location=s.source_location,
                ))
            elif re.match(r"^date(?:\s*[:\-–—][\s\t]*|\t+)(.*)$", txt, re.IGNORECASE):
                m = re.match(r"^date(?:\s*[:\-–—][\s\t]*|\t+)(.*)$", txt, re.IGNORECASE)
                val = m.group(1).strip() if m else txt
                handled_segment_ids.add(s.segment_id)
                classified.append(DocumentElement(
                    id="doc_metadata_date",
                    category="DOCUMENT_METADATA",
                    label="Document Date",
                    current_value=val,
                    location=s.source_location.readable_location,
                    element_ref={"type": "field_paragraph", "indices": [s.source_location.paragraph_index or 0], "prefix": "Date: "},
                    replacement_type="date",
                    is_editable=True,
                    confidence="Needs confirmation",
                    confidence_reason="Assignment issuance / submission date.",
                    source_segment_id=s.segment_id,
                    source_location=s.source_location,
                ))

        # Remaining question blocks
        for s in segments:
            if s.is_empty or s.segment_id in handled_segment_ids:
                continue
            is_q = bool(re.match(r"^\d+\s*[\.\)]\s*", s.normalized_text))
            unclassified.append(DocumentElement(
                id=f"coursework_{s.segment_id}",
                category="DOCUMENT_CONTENT",
                label=f"Question / Exercise ({s.source_location.readable_location})" if is_q else f"Coursework Item ({s.source_location.readable_location})",
                current_value=s.raw_text,
                location=s.source_location.readable_location,
                element_ref={"type": "paragraph", "indices": [s.source_location.paragraph_index or 0]},
                replacement_type="textarea" if len(s.raw_text) > 80 else "text",
                is_editable=True,
                confidence="Needs confirmation",
                confidence_reason="Extracted academic question block.",
                source_segment_id=s.segment_id,
                source_location=s.source_location,
            ))

        categories = ["DOCUMENT_METADATA", "DOCUMENT_CONTENT"]
        summary = f"Academic Coursework: {len(classified)} metadata fields, {len(unclassified)} questions/exercises extracted."
        return SemanticInterpretationResult("ACADEMIC_COURSEWORK", classified, unclassified, categories, summary)

    def _interpret_generic_document(
        self,
        segments: List[ExtractedSegment],
        full_text: str,
        rel_thumbnails: Dict[str, str],
        rel_meta: Dict[str, Dict[str, Any]],
    ) -> SemanticInterpretationResult:
        unclassified: List[DocumentElement] = []
        for s in segments:
            if s.is_empty:
                continue
            unclassified.append(DocumentElement(
                id=f"generic_{s.segment_id}",
                category="DOCUMENT_CONTENT",
                label=f"Content: {s.source_location.readable_location}",
                current_value=s.raw_text,
                location=s.source_location.readable_location,
                element_ref={"type": "paragraph", "indices": [s.source_location.paragraph_index or 0]},
                replacement_type="textarea" if len(s.raw_text) > 80 else "text",
                is_editable=True,
                confidence="Needs confirmation",
                confidence_reason="Extracted general document paragraph.",
                source_segment_id=s.segment_id,
                source_location=s.source_location,
                formatting_metadata=s.formatting.model_dump(),
            ))

        categories = ["DOCUMENT_CONTENT"]
        summary = f"General Document: {len(unclassified)} paragraphs and sections extracted."
        return SemanticInterpretationResult("GENERIC_DOCUMENT", [], unclassified, categories, summary)
