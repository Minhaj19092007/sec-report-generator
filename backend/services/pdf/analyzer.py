import io
from pathlib import Path
from typing import List, Dict, Any, Optional
import pypdf

from backend.models.pdf_schemas import (
    PdfStructuralModel,
    PdfMetadata,
    PdfPageInfo,
    PdfLinkInfo,
    PdfImageInfo,
)

class PdfAnalyzer:
    """
    Dedicated analyzer for extracting structural models from PDF documents.
    Strictly isolated: does not import or use any DOCX or report-specific components.
    """

    @classmethod
    def analyze_bytes(cls, pdf_bytes: bytes, session_id: str, filename: str, version: int = 0) -> PdfStructuralModel:
        reader = pypdf.PdfReader(io.BytesIO(pdf_bytes))
        page_count = len(reader.pages)

        # Extract Metadata
        meta_dict = reader.metadata or {}
        pdf_meta = PdfMetadata(
            title=getattr(meta_dict, "title", None) or meta_dict.get("/Title"),
            author=getattr(meta_dict, "author", None) or meta_dict.get("/Author"),
            subject=getattr(meta_dict, "subject", None) or meta_dict.get("/Subject"),
            keywords=getattr(meta_dict, "keywords", None) or meta_dict.get("/Keywords"),
            creator=getattr(meta_dict, "creator", None) or meta_dict.get("/Creator"),
            producer=getattr(meta_dict, "producer", None) or meta_dict.get("/Producer"),
            creation_date=str(meta_dict.get("/CreationDate", "")),
            modification_date=str(meta_dict.get("/ModDate", "")),
        )

        pages: List[PdfPageInfo] = []
        links: List[PdfLinkInfo] = []
        images: List[PdfImageInfo] = []

        for p_idx, page in enumerate(reader.pages):
            page_num = p_idx + 1
            # Dimensions & rotation
            mb = page.mediabox
            width = float(mb.width) if mb else 612.0
            height = float(mb.height) if mb else 792.0
            rot = int(page.rotation) if hasattr(page, "rotation") and page.rotation else 0

            # Text extraction
            try:
                raw_text = page.extract_text() or ""
            except Exception:
                raw_text = ""
            
            clean_text = " ".join(raw_text.split())
            text_preview = clean_text[:200] if clean_text else "[No extractable text]"

            # Image extraction
            page_images_count = 0
            try:
                if hasattr(page, "images"):
                    for img_idx, img in enumerate(page.images):
                        page_images_count += 1
                        images.append(PdfImageInfo(
                            image_id=f"img_p{page_num}_{img_idx + 1}",
                            page_number=page_num,
                            name=getattr(img, "name", f"image_{img_idx + 1}"),
                            format="PNG",
                        ))
            except Exception:
                pass

            # Link extraction
            page_links_count = 0
            try:
                if hasattr(page, "annotations") and page.annotations:
                    for a_idx, annot in enumerate(page.annotations):
                        annot_obj = annot.get_object() if hasattr(annot, "get_object") else annot
                        subtype = annot_obj.get("/Subtype")
                        if subtype == "/Link":
                            action = annot_obj.get("/A")
                            uri = None
                            if action:
                                action_obj = action.get_object() if hasattr(action, "get_object") else action
                                uri = action_obj.get("/URI")
                            if uri:
                                page_links_count += 1
                                rect = [float(x) for x in annot_obj.get("/Rect", [])]
                                links.append(PdfLinkInfo(
                                    link_id=f"link_p{page_num}_{a_idx + 1}",
                                    page_number=page_num,
                                    url=str(uri),
                                    rect=rect,
                                ))
            except Exception:
                pass

            pages.append(PdfPageInfo(
                page_number=page_num,
                width=round(width, 1),
                height=round(height, 1),
                rotation=rot % 360,
                text_char_count=len(raw_text),
                text_preview=text_preview,
                image_count=page_images_count,
                link_count=page_links_count,
            ))

        return PdfStructuralModel(
            session_id=session_id,
            filename=filename,
            file_size=len(pdf_bytes),
            page_count=page_count,
            metadata=pdf_meta,
            pages=pages,
            links=links,
            images=images,
            version=version,
            version_id=f"v{version}",
            can_undo=version > 0,
            can_redo=False,
        )

    @classmethod
    def analyze_file(cls, pdf_path: Path, session_id: str, filename: str, version: int = 0) -> PdfStructuralModel:
        content = pdf_path.read_bytes()
        return cls.analyze_bytes(content, session_id, filename, version=version)
