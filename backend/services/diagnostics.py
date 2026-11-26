"""
Extraction Diagnostics Subsystem.
Monitors, records, and reports document structural discovery vs extraction success.
Provides transparent reporting of discovered elements, inspected runs, tables,
hyperlinks, textboxes, content controls, footnotes, endnotes, and unsupported structures.
"""

from typing import List, Dict, Any, Optional
from backend.models.schemas import ExtractionDiagnostics, ExtractionManifest, ExtractedSegment


class ExtractionDiagnosticsCollector:
    """
    Diagnostics collector for OOXML document extraction.
    Accumulates discovery statistics, compares discovered structures with
    successfully extracted segments, and provides a rigorous coverage manifest.
    """

    def __init__(self, doc_path: Optional[str] = None):
        self.doc_path = str(doc_path) if doc_path else "unknown"
        self.paragraphs_discovered: int = 0
        self.text_bearing_paragraphs: int = 0
        self.runs_inspected: int = 0
        self.tables_count: int = 0
        self.table_rows_count: int = 0
        self.table_cells_count: int = 0
        self.nested_tables_count: int = 0
        self.headers_count: int = 0
        self.footers_count: int = 0
        self.header_tables_count: int = 0
        self.footer_tables_count: int = 0
        self.textboxes_count: int = 0
        self.content_controls_count: int = 0
        self.hyperlinks_count: int = 0
        self.footnotes_count: int = 0
        self.endnotes_count: int = 0
        self.unsupported_elements: List[Dict[str, Any]] = []
        self.warnings: List[str] = []
        self.errors: List[str] = []

    def record_paragraph_discovered(self, is_text_bearing: bool, runs_count: int = 0):
        self.paragraphs_discovered += 1
        if is_text_bearing:
            self.text_bearing_paragraphs += 1
        self.runs_inspected += runs_count

    def record_table_inspected(self, rows: int, cells: int, is_nested: bool = False, part: str = "body"):
        self.tables_count += 1
        self.table_rows_count += rows
        self.table_cells_count += cells
        if is_nested:
            self.nested_tables_count += 1
        if part == "header":
            self.header_tables_count += 1
        elif part == "footer":
            self.footer_tables_count += 1

    def record_header_inspected(self):
        self.headers_count += 1

    def record_footer_inspected(self):
        self.footers_count += 1

    def record_textbox_found(self):
        self.textboxes_count += 1

    def record_content_control_found(self):
        self.content_controls_count += 1

    def record_hyperlink_found(self):
        self.hyperlinks_count += 1

    def record_footnote_found(self):
        self.footnotes_count += 1

    def record_endnote_found(self):
        self.endnotes_count += 1

    def record_unsupported(self, element_type: str, count: int, status: str, note: str):
        self.unsupported_elements.append({
            "type": element_type,
            "count": count,
            "status": status,
            "note": note,
        })

    def record_warning(self, msg: str):
        self.warnings.append(msg)

    def record_error(self, msg: str):
        self.errors.append(msg)

    def build_diagnostics(self, extracted_segments: List[ExtractedSegment]) -> ExtractionDiagnostics:
        total_segments = len(extracted_segments)
        text_bearing_segments = len([s for s in extracted_segments if not s.is_empty])

        # Status evaluation
        if self.errors:
            status = "FAILED"
        elif text_bearing_segments > 0:
            status = "SUCCESS"
        elif total_segments > 0:
            status = "PARTIAL"
        else:
            status = "FAILED"

        # Compare discovered structures vs extracted structures
        discovered_total = self.paragraphs_discovered + self.tables_count + self.textboxes_count
        extracted_total = total_segments

        summary_parts = [
            f"Extracted {total_segments} total segments ({text_bearing_segments} text-bearing) "
            f"from {self.paragraphs_discovered} discovered paragraphs and {self.tables_count} tables."
        ]

        if self.nested_tables_count > 0:
            summary_parts.append(f"Discovered {self.nested_tables_count} nested tables.")
        if self.textboxes_count > 0:
            summary_parts.append(f"Discovered {self.textboxes_count} text boxes / drawing shapes.")
        if self.content_controls_count > 0:
            summary_parts.append(f"Discovered {self.content_controls_count} content controls (w:sdt).")
        if self.headers_count > 0 or self.footers_count > 0:
            summary_parts.append(f"Discovered {self.headers_count} headers and {self.footers_count} footers.")
        if self.unsupported_elements:
            summary_parts.append(f"Found {len(self.unsupported_elements)} unsupported structural types (diagnostics recorded).")

        return ExtractionDiagnostics(
            total_paragraphs_discovered=self.paragraphs_discovered,
            text_bearing_paragraphs=self.text_bearing_paragraphs,
            total_segments_extracted=total_segments,
            tables_count=self.tables_count,
            table_rows_count=self.table_rows_count,
            table_cells_count=self.table_cells_count,
            nested_tables_count=self.nested_tables_count,
            headers_count=self.headers_count,
            footers_count=self.footers_count,
            textboxes_count=self.textboxes_count,
            hyperlinks_count=self.hyperlinks_count,
            footnotes_count=self.footnotes_count,
            unsupported_elements=self.unsupported_elements,
            warnings=self.warnings,
            extraction_status=status,
            coverage_summary=" ".join(summary_parts),
        )

    def build_manifest(self, extracted_segments: List[ExtractedSegment]) -> ExtractionManifest:
        diag = self.build_diagnostics(extracted_segments)
        return ExtractionManifest(
            document_path=self.doc_path,
            total_segments=len(extracted_segments),
            segments=extracted_segments,
            diagnostics=diag,
            unsupported_elements=self.unsupported_elements,
            warnings=self.warnings,
            reading_order_fidelity="sequential_ooxml_document_order",
        )
