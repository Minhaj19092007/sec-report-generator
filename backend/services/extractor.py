import os
import re
import uuid
from typing import List, Dict, Any, Optional, Tuple, Set
from pathlib import Path
import docx
from docx.oxml import OxmlElement
from docx.shared import Pt, RGBColor

from backend.models.schemas import (
    SourceLocation,
    FormattingMetadata,
    ExtractedSegment,
    ExtractionDiagnostics,
    ExtractionManifest,
)
from backend.services.diagnostics import ExtractionDiagnosticsCollector

# OpenXML Namespaces
NSMAP = {
    "w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main",
    "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
    "wp": "http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing",
    "a": "http://schemas.openxmlformats.org/drawingml/2006/main",
    "pic": "http://schemas.openxmlformats.org/drawingml/2006/picture",
    "wps": "http://schemas.microsoft.com/office/word/2010/wordprocessingShape",
    "v": "urn:schemas-microsoft-com:vml",
    "m": "http://schemas.openxmlformats.org/officeDocument/2006/math",
}

W_NS = NSMAP["w"]
R_NS = NSMAP["r"]

# Ensure all namespaces are registered in python-docx's oxml
docx.oxml.ns.nsmap.update({
    "v": "urn:schemas-microsoft-com:vml",
    "wps": "http://schemas.microsoft.com/office/word/2010/wordprocessingShape",
    "m": "http://schemas.openxmlformats.org/officeDocument/2006/math",
})


def clean_text_preserve_tabs(text: str) -> str:
    """Normalize unicode spaces and excess whitespace while strictly preserving tabs."""
    if not text:
        return ""
    text = re.sub(r'[\u00a0\u2000-\u200b]', ' ', text)
    text = re.sub(r'[^\S\t\n\r]+', ' ', text)
    return text.strip(' \n\r')


def normalize_text_for_search(text: str) -> str:
    """Normalize all spaces, tabs, and line breaks into standard spaces for search/indexing."""
    if not text:
        return ""
    text = re.sub(r'[\u00a0\u2000-\u200b\s]+', ' ', text)
    return text.strip()


def extract_run_details(run_element, doc_part: Any = None, is_hl: bool = False, hl_r_id: Optional[str] = None) -> Dict[str, Any]:
    """Extract text and full formatting metadata from a single <w:r> element."""
    parts = []
    for elem in run_element:
        el_tag = elem.tag.split("}")[-1] if "}" in elem.tag else elem.tag
        if el_tag == "t":
            parts.append(elem.text or "")
        elif el_tag == "tab":
            parts.append("\t")
        elif el_tag in ("br", "cr"):
            parts.append("\n")
        elif el_tag == "sym":
            # Symbol font character
            char_hex = elem.attrib.get(f"{{{W_NS}}}char")
            if char_hex:
                try:
                    parts.append(chr(int(char_hex, 16)))
                except Exception:
                    pass
    raw_text = "".join(parts)

    # Bold
    b = bool(run_element.xpath('./w:rPr/w:b[not(@w:val="0" or @w:val="false")]'))
    # Italic
    i = bool(run_element.xpath('./w:rPr/w:i[not(@w:val="0" or @w:val="false")]'))
    # Underline
    u = bool(run_element.xpath('./w:rPr/w:u[not(@w:val="none")]'))

    # Font name (check ascii, hAnsi, cs)
    rFonts = run_element.xpath('./w:rPr/w:rFonts')
    font_name = None
    if rFonts:
        font_name = (
            rFonts[0].attrib.get(f"{{{W_NS}}}ascii")
            or rFonts[0].attrib.get(f"{{{W_NS}}}hAnsi")
            or rFonts[0].attrib.get(f"{{{W_NS}}}cs")
        )

    # Font size
    sz = run_element.xpath('./w:rPr/w:sz')
    font_size_pt = None
    if sz:
        try:
            font_size_pt = float(sz[0].attrib.get(f"{{{W_NS}}}val", 0)) / 2.0
        except Exception:
            pass

    # Color
    color_elem = run_element.xpath('./w:rPr/w:color')
    color_val = color_elem[0].attrib.get(f"{{{W_NS}}}val") if color_elem else None

    # Highlight
    hl_elem = run_element.xpath('./w:rPr/w:highlight')
    highlight_val = hl_elem[0].attrib.get(f"{{{W_NS}}}val") if hl_elem else None

    # Hyperlink target
    hl_url = None
    if is_hl and hl_r_id and doc_part and hasattr(doc_part, "rels") and hl_r_id in doc_part.rels:
        try:
            hl_url = doc_part.rels[hl_r_id].target_ref
        except Exception:
            pass

    return {
        "text": raw_text,
        "is_bold": b,
        "is_italic": i,
        "is_underline": u,
        "font_name": font_name,
        "font_size_pt": font_size_pt,
        "color_rgb": color_val,
        "highlight": highlight_val,
        "is_hyperlink": is_hl,
        "hyperlink_r_id": hl_r_id,
        "hyperlink_target": hl_url,
        "xml_element": run_element,
    }


def extract_paragraph_data(
    p_element,
    doc_part: Any,
    location: SourceLocation,
    segment_prefix: str = "seg"
) -> ExtractedSegment:
    """
    Extract a paragraph XML element into an ExtractedSegment with full run-level metadata,
    supporting hyperlinks, tabs, breaks, numbering, alignment, and styles.
    """
    runs_data: List[Dict[str, Any]] = []
    curr_char = 0

    # Paragraph style and alignment
    pPr = p_element.xpath('./w:pPr')
    style_name = None
    alignment = None
    list_level = None
    list_num_id = None

    if pPr:
        p_style = pPr[0].xpath('./w:pStyle')
        if p_style:
            style_name = p_style[0].attrib.get(f"{{{W_NS}}}val")

        jc = pPr[0].xpath('./w:jc')
        if jc:
            alignment = jc[0].attrib.get(f"{{{W_NS}}}val")

        numPr = pPr[0].xpath('./w:numPr')
        if numPr:
            ilvl = numPr[0].xpath('./w:ilvl')
            numId = numPr[0].xpath('./w:numId')
            if ilvl:
                try:
                    list_level = int(ilvl[0].attrib.get(f"{{{W_NS}}}val", 0))
                except Exception:
                    pass
            if numId:
                try:
                    list_num_id = int(numId[0].attrib.get(f"{{{W_NS}}}val", 0))
                except Exception:
                    pass

    # Traverse child elements of paragraph in document order
    for child in p_element:
        tag = child.tag.split("}")[-1] if "}" in child.tag else child.tag
        if tag == "r":
            rd = extract_run_details(child, doc_part, is_hl=False)
            t_len = len(rd["text"])
            rd["char_start"] = curr_char
            rd["char_end"] = curr_char + t_len
            runs_data.append(rd)
            curr_char += t_len

        elif tag == "hyperlink":
            hl_r_id = child.attrib.get(f"{{{R_NS}}}id")
            for hr in child.xpath('./w:r'):
                rd = extract_run_details(hr, doc_part, is_hl=True, hl_r_id=hl_r_id)
                t_len = len(rd["text"])
                rd["char_start"] = curr_char
                rd["char_end"] = curr_char + t_len
                runs_data.append(rd)
                curr_char += t_len

    raw_text = "".join(r["text"] for r in runs_data)
    normalized_text = normalize_text_for_search(raw_text)

    # Primary formatting metadata from dominant/first run
    first_run = runs_data[0] if runs_data else {}
    formatting = FormattingMetadata(
        is_bold=first_run.get("is_bold", False),
        is_italic=first_run.get("is_italic", False),
        is_underline=first_run.get("is_underline", False),
        font_name=first_run.get("font_name"),
        font_size_pt=first_run.get("font_size_pt"),
        color_rgb=first_run.get("color_rgb"),
        highlight=first_run.get("highlight"),
        style_name=style_name,
        alignment=alignment,
        list_level=list_level,
        list_num_id=list_num_id,
        is_hyperlink=any(r.get("is_hyperlink") for r in runs_data),
        hyperlink_target=next((r.get("hyperlink_target") for r in runs_data if r.get("hyperlink_target")), None),
        hyperlink_r_id=next((r.get("hyperlink_r_id") for r in runs_data if r.get("hyperlink_r_id")), None),
    )

    clean_runs = [{k: v for k, v in r.items() if k != "xml_element"} for r in runs_data]

    element_type = location.part_type + "_paragraph" if location.part_type not in ("body", "paragraph") else "paragraph"

    return ExtractedSegment(
        segment_id=segment_prefix,
        source_location=location,
        raw_text=raw_text,
        normalized_text=normalized_text,
        formatting=formatting,
        runs=clean_runs,
        element_type=element_type,
        is_empty=(len(raw_text.strip()) == 0),
    )


class OOXMLTraverser:
    """
    OOXML Structure Traverser.
    Inspects docx elements and underlying OpenXML packages without double-processing.
    Handles recursive nested tables, multi-paragraph cells, textboxes, content controls,
    section headers/footers, and footnotes/endnotes.
    """

    def __init__(self, doc: docx.Document, collector: ExtractionDiagnosticsCollector):
        self.doc = doc
        self.collector = collector
        self.seen_nodes: Set[Any] = set()

    def traverse(self) -> List[ExtractedSegment]:
        segments: List[ExtractedSegment] = []

        # 1. Headers across sections
        segments.extend(self._traverse_headers())

        # 2. Main document body
        segments.extend(self._traverse_body())

        # 3. Shape textboxes
        segments.extend(self._traverse_textboxes())

        # 4. Footnotes & Endnotes
        segments.extend(self._traverse_footnotes_and_endnotes())

        # 5. Footers across sections
        segments.extend(self._traverse_footers())

        # 6. Unsupported structures scan
        self._scan_unsupported()

        return segments

    def _traverse_headers(self) -> List[ExtractedSegment]:
        segments: List[ExtractedSegment] = []
        seen_headers: Set[Any] = set()

        for s_idx, section in enumerate(self.doc.sections):
            header = section.header
            if not header or not hasattr(header, "_element") or header._element is None:
                continue

            if header._element in seen_headers:
                continue
            seen_headers.add(header._element)
            self.collector.record_header_inspected()

            # Header Paragraphs
            for p_idx, p in enumerate(header.paragraphs):
                if p._element in self.seen_nodes:
                    continue
                loc = SourceLocation(
                    part_type="header",
                    section_index=s_idx,
                    paragraph_index=p_idx,
                    xpath=f"/w:document/w:header[{s_idx+1}]/w:p[{p_idx+1}]",
                    readable_location=f"Header (Section {s_idx+1}) / Paragraph {p_idx+1}",
                )
                seg = extract_paragraph_data(p._element, header.part, loc, f"seg_hdr_{s_idx}_p{p_idx}")
                segments.append(seg)
                self.seen_nodes.add(p._element)
                self.collector.record_paragraph_discovered(not seg.is_empty, len(seg.runs))

            # Header Tables
            for t_idx, table in enumerate(header.tables):
                t_segs = self._traverse_table(
                    table,
                    header.part,
                    section_idx=s_idx,
                    table_idx=t_idx,
                    part_name="header",
                    parent_label=f"Header (Section {s_idx+1}) Table {t_idx+1}"
                )
                segments.extend(t_segs)

        return segments

    def _traverse_footers(self) -> List[ExtractedSegment]:
        segments: List[ExtractedSegment] = []
        seen_footers: Set[Any] = set()

        for s_idx, section in enumerate(self.doc.sections):
            footer = section.footer
            if not footer or not hasattr(footer, "_element") or footer._element is None:
                continue

            if footer._element in seen_footers:
                continue
            seen_footers.add(footer._element)
            self.collector.record_footer_inspected()

            for p_idx, p in enumerate(footer.paragraphs):
                if p._element in self.seen_nodes:
                    continue
                loc = SourceLocation(
                    part_type="footer",
                    section_index=s_idx,
                    paragraph_index=p_idx,
                    xpath=f"/w:document/w:footer[{s_idx+1}]/w:p[{p_idx+1}]",
                    readable_location=f"Footer (Section {s_idx+1}) / Paragraph {p_idx+1}",
                )
                seg = extract_paragraph_data(p._element, footer.part, loc, f"seg_ftr_{s_idx}_p{p_idx}")
                segments.append(seg)
                self.seen_nodes.add(p._element)
                self.collector.record_paragraph_discovered(not seg.is_empty, len(seg.runs))

            for t_idx, table in enumerate(footer.tables):
                t_segs = self._traverse_table(
                    table,
                    footer.part,
                    section_idx=s_idx,
                    table_idx=t_idx,
                    part_name="footer",
                    parent_label=f"Footer (Section {s_idx+1}) Table {t_idx+1}"
                )
                segments.extend(t_segs)

        return segments

    def _traverse_body(self) -> List[ExtractedSegment]:
        segments: List[ExtractedSegment] = []
        body = self.doc._body._element
        p_counter = 0
        t_counter = 0

        for child in body:
            tag = child.tag.split("}")[-1] if "}" in child.tag else child.tag

            if tag == "p":
                if child in self.seen_nodes:
                    continue
                loc = SourceLocation(
                    part_type="body",
                    section_index=0,
                    paragraph_index=p_counter,
                    xpath=f"/w:document/w:body/w:p[{p_counter+1}]",
                    readable_location=f"Body / Paragraph {p_counter+1}",
                )
                seg = extract_paragraph_data(child, self.doc.part, loc, f"seg_body_p{p_counter}")
                segments.append(seg)
                self.seen_nodes.add(child)
                self.collector.record_paragraph_discovered(not seg.is_empty, len(seg.runs))
                p_counter += 1

            elif tag == "tbl":
                tbl_obj = next((t for t in self.doc.tables if t._tbl == child), None)
                if tbl_obj:
                    t_segs = self._traverse_table(tbl_obj, self.doc.part, 0, t_counter, part_name="body")
                else:
                    t_segs = self._traverse_xml_table(child, self.doc.part, 0, t_counter, part_name="body")
                segments.extend(t_segs)
                t_counter += 1

            elif tag == "sdt":
                # Content Control (w:sdt)
                self.collector.record_content_control_found()
                sdt_ps = child.xpath('.//w:sdtContent//w:p')
                for sdt_p in sdt_ps:
                    if sdt_p not in self.seen_nodes:
                        loc = SourceLocation(
                            part_type="content_control",
                            section_index=0,
                            paragraph_index=p_counter,
                            xpath=f"/w:document/w:body/w:sdt/w:p[{p_counter+1}]",
                            readable_location=f"Content Control / Paragraph {p_counter+1}",
                        )
                        seg = extract_paragraph_data(sdt_p, self.doc.part, loc, f"seg_sdt_p{p_counter}")
                        segments.append(seg)
                        self.seen_nodes.add(sdt_p)
                        self.collector.record_paragraph_discovered(not seg.is_empty, len(seg.runs))
                        p_counter += 1

        return segments

    def _traverse_table(
        self,
        table: docx.table.Table,
        doc_part: Any,
        section_idx: int = 0,
        table_idx: int = 0,
        part_name: str = "body",
        parent_label: str = ""
    ) -> List[ExtractedSegment]:
        segments: List[ExtractedSegment] = []
        label_prefix = parent_label or f"Table {table_idx+1}"

        rows_count = len(table.rows)
        cells_count = sum(len(r.cells) for r in table.rows)
        self.collector.record_table_inspected(rows_count, cells_count, is_nested=False, part=part_name)

        for r_idx, row in enumerate(table.rows):
            for c_idx, cell in enumerate(row.cells):
                # Paragraphs in cell (multi-paragraph support)
                for cp_idx, p in enumerate(cell.paragraphs):
                    if p._element in self.seen_nodes:
                        continue
                    loc = SourceLocation(
                        part_type="table",
                        section_index=section_idx,
                        table_index=table_idx,
                        row_index=r_idx,
                        col_index=c_idx,
                        cell_paragraph_index=cp_idx,
                        xpath=f"/w:document/w:body/w:tbl[{table_idx+1}]/w:tr[{r_idx+1}]/w:tc[{c_idx+1}]/w:p[{cp_idx+1}]",
                        readable_location=f"{label_prefix} / Row {r_idx+1} / Col {c_idx+1}" + (f" / Line {cp_idx+1}" if len(cell.paragraphs) > 1 else ""),
                    )
                    seg = extract_paragraph_data(p._element, doc_part, loc, f"seg_tbl{table_idx}_r{r_idx}_c{c_idx}_p{cp_idx}")
                    segments.append(seg)
                    self.seen_nodes.add(p._element)
                    self.collector.record_paragraph_discovered(not seg.is_empty, len(seg.runs))

                # Recursive nested tables inside cell
                nested_tbls = cell._tc.xpath('./w:tbl')
                for nt_i, nt_xml in enumerate(nested_tbls):
                    nested_label = f"{label_prefix} / Row {r_idx+1} / Col {c_idx+1} (Nested Table {nt_i+1})"
                    n_segs = self._traverse_xml_table(
                        nt_xml,
                        doc_part,
                        section_idx,
                        table_idx=table_idx,
                        part_name="nested_table",
                        parent_label=nested_label,
                        is_nested=True
                    )
                    segments.extend(n_segs)

        return segments

    def _traverse_xml_table(
        self,
        tbl_element,
        doc_part: Any,
        section_idx: int = 0,
        table_idx: int = 0,
        part_name: str = "body",
        parent_label: str = "",
        is_nested: bool = False
    ) -> List[ExtractedSegment]:
        segments: List[ExtractedSegment] = []
        label_prefix = parent_label or f"Table {table_idx+1}"
        rows = tbl_element.xpath('./w:tr')
        rows_count = len(rows)
        cells_count = sum(len(r.xpath('./w:tc')) for r in rows)
        self.collector.record_table_inspected(rows_count, cells_count, is_nested=is_nested, part=part_name)

        for r_idx, row in enumerate(rows):
            cells = row.xpath('./w:tc')
            for c_idx, cell in enumerate(cells):
                ps = cell.xpath('./w:p')
                for cp_idx, p in enumerate(ps):
                    if p in self.seen_nodes:
                        continue
                    loc = SourceLocation(
                        part_type="nested_table" if is_nested else "table",
                        section_index=section_idx,
                        table_index=table_idx,
                        row_index=r_idx,
                        col_index=c_idx,
                        cell_paragraph_index=cp_idx,
                        xpath=f"//w:tbl/w:tr[{r_idx+1}]/w:tc[{c_idx+1}]/w:p[{cp_idx+1}]",
                        readable_location=f"{label_prefix} / Row {r_idx+1} / Col {c_idx+1}" + (f" / Line {cp_idx+1}" if len(ps) > 1 else ""),
                    )
                    seg = extract_paragraph_data(p, doc_part, loc, f"seg_tbl{table_idx}_r{r_idx}_c{c_idx}_p{cp_idx}")
                    segments.append(seg)
                    self.seen_nodes.add(p)
                    self.collector.record_paragraph_discovered(not seg.is_empty, len(seg.runs))

                # Deeply nested tables
                sub_nested = cell.xpath('./w:tbl')
                for snt_i, snt_xml in enumerate(sub_nested):
                    sub_label = f"{label_prefix} / Row {r_idx+1} / Col {c_idx+1} (Deep Nested {snt_i+1})"
                    segments.extend(
                        self._traverse_xml_table(snt_xml, doc_part, section_idx, table_idx, part_name="nested_table", parent_label=sub_label, is_nested=True)
                    )

        return segments

    def _traverse_textboxes(self) -> List[ExtractedSegment]:
        segments: List[ExtractedSegment] = []
        txbx_ps = self.doc._body._element.xpath('.//w:txbxContent//w:p | .//v:textbox//w:p')
        tb_counter = 0

        for p in txbx_ps:
            if p in self.seen_nodes:
                continue
            tb_counter += 1
            self.collector.record_textbox_found()
            loc = SourceLocation(
                part_type="textbox",
                section_index=0,
                paragraph_index=tb_counter - 1,
                textbox_id=f"textbox_{tb_counter}",
                xpath=f"//w:txbxContent//w:p[{tb_counter}]",
                readable_location=f"Text Box {tb_counter}",
            )
            seg = extract_paragraph_data(p, self.doc.part, loc, f"seg_txbx_{tb_counter}")
            segments.append(seg)
            self.seen_nodes.add(p)
            self.collector.record_paragraph_discovered(not seg.is_empty, len(seg.runs))

        return segments

    def _traverse_footnotes_and_endnotes(self) -> List[ExtractedSegment]:
        segments: List[ExtractedSegment] = []
        try:
            for rel in self.doc.part.rels.values():
                if "footnotes" in rel.target_ref:
                    fn_part = rel.target_part
                    fn_ps = fn_part._element.xpath('.//w:footnote[not(@w:type="separator" or @w:type="continuationSeparator")]//w:p')
                    for fn_idx, p in enumerate(fn_ps):
                        if p in self.seen_nodes:
                            continue
                        self.collector.record_footnote_found()
                        loc = SourceLocation(
                            part_type="footnote",
                            section_index=0,
                            paragraph_index=fn_idx,
                            readable_location=f"Footnote {fn_idx+1}",
                        )
                        seg = extract_paragraph_data(p, fn_part, loc, f"seg_fn_{fn_idx}")
                        segments.append(seg)
                        self.seen_nodes.add(p)
                        self.collector.record_paragraph_discovered(not seg.is_empty, len(seg.runs))

                elif "endnotes" in rel.target_ref:
                    en_part = rel.target_part
                    en_ps = en_part._element.xpath('.//w:endnote[not(@w:type="separator" or @w:type="continuationSeparator")]//w:p')
                    for en_idx, p in enumerate(en_ps):
                        if p in self.seen_nodes:
                            continue
                        self.collector.record_endnote_found()
                        loc = SourceLocation(
                            part_type="endnote",
                            section_index=0,
                            paragraph_index=en_idx,
                            readable_location=f"Endnote {en_idx+1}",
                        )
                        seg = extract_paragraph_data(p, en_part, loc, f"seg_en_{en_idx}")
                        segments.append(seg)
                        self.seen_nodes.add(p)
                        self.collector.record_paragraph_discovered(not seg.is_empty, len(seg.runs))
        except Exception as e:
            self.collector.record_warning(f"Error inspecting footnotes/endnotes: {str(e)}")

        return segments

    def _scan_unsupported(self):
        body = self.doc._body._element

        maths = body.xpath('.//m:oMath')
        if maths:
            self.collector.record_unsupported(
                "OMath (Equation)",
                len(maths),
                "Partially supported (plain text extracted if represented in runs)",
                "Mathematical equation symbols and matrix layouts require MathML rendering."
            )

        dels = body.xpath('.//w:del')
        if dels:
            self.collector.record_unsupported(
                "Tracked Deletions (w:del)",
                len(dels),
                "Excluded for document safety",
                "Deleted tracked revisions are preserved in the original file but omitted from active extraction."
            )

        oles = body.xpath('.//w:object')
        if oles:
            self.collector.record_unsupported(
                "Embedded OLE Object",
                len(oles),
                "Unsupported for text replacement",
                "External OLE embedded objects (Excel sheets, binary objects) require host application runtime."
            )


class DocumentExtractor:
    """
    Primary Entry Point for Dedicated Extraction Subsystem.
    Provides decoupled, 100% text-bearing extraction independent of document classification.
    """

    def __init__(self, doc_path: Path):
        self.doc_path = Path(doc_path)
        self.doc = docx.Document(str(doc_path))
        self.collector = ExtractionDiagnosticsCollector(str(self.doc_path))
        self.traverser = OOXMLTraverser(self.doc, self.collector)

    def extract_all(self) -> Tuple[List[ExtractedSegment], ExtractionDiagnostics]:
        segments = self.traverser.traverse()
        diagnostics = self.collector.build_diagnostics(segments)
        return segments, diagnostics

    def extract_manifest(self) -> ExtractionManifest:
        segments = self.traverser.traverse()
        return self.collector.build_manifest(segments)
