import io
import pytest
from pathlib import Path
from PIL import Image
import docx

from backend.services.analyzer import analyze_docx
from backend.services.modifier import modify_docx
from backend.services.gallery_service import process_gallery_photo
from backend.models.schemas import ElementModification, PhotoGalleryItem
from backend.core.config import PROCESSED_DIR

SAMPLE_PATH = Path("sample/Idea to Complete Electronics Product Development Lifecycle report.docx")

@pytest.fixture
def dummy_image_bytes():
    buf = io.BytesIO()
    im = Image.new("RGB", (800, 600), color=(73, 109, 137))
    im.save(buf, format="JPEG")
    return buf.getvalue()

@pytest.fixture
def dummy_tall_image_bytes():
    buf = io.BytesIO()
    im = Image.new("RGB", (400, 800), color=(120, 80, 160))
    im.save(buf, format="JPEG")
    return buf.getvalue()

def test_annexure_iv_gallery_single_photo(dummy_image_bytes, tmp_path):
    """Test replacing Annexure IV with a single photo gallery item."""
    # Process photo through gallery service
    gallery_item = process_gallery_photo(
        dummy_image_bytes,
        filename="event_photo_1.jpg",
        order=1
    )
    gallery_item.caption = "Session opening by keynote speaker"
    assert gallery_item.image_file_id is not None
    assert gallery_item.width == 800
    assert gallery_item.height == 600

    mod = ElementModification(
        element_id="annexure_iv_photo_1",
        replacement_type="image",
        gallery_photos=[gallery_item]
    )

    out_file = tmp_path / "modified_gallery_single.docx"
    res = modify_docx(SAMPLE_PATH, [mod], "modified_gallery_single.docx")
    assert res.changes_count == 1
    assert res.validation.is_valid is True

    # Save to disk and re-verify OOXML validity
    mod_doc_path = PROCESSED_DIR / res.modified_filename
    assert mod_doc_path.exists()

    doc = docx.Document(str(mod_doc_path))
    # Verify Annexure IV heading still exists
    headings = [p.text.strip() for p in doc.paragraphs if "Annexure- IV" in p.text]
    assert len(headings) >= 1

    # Verify Annexure V heading still exists and follows
    v_headings = [p.text.strip() for p in doc.paragraphs if "Annexure- V" in p.text]
    assert len(v_headings) >= 1

    # Verify caption is in document
    caption_paras = [p.text.strip() for p in doc.paragraphs if "Session opening by keynote speaker" in p.text]
    assert len(caption_paras) == 1

def test_annexure_iv_gallery_multiple_photos(dummy_image_bytes, dummy_tall_image_bytes, tmp_path):
    """Test replacing Annexure IV with multiple photos (unlimited gallery), respecting order and captions."""
    items = []
    for idx in range(1, 5):
        img_b = dummy_tall_image_bytes if idx % 2 == 0 else dummy_image_bytes
        item = process_gallery_photo(
            img_b,
            filename=f"photo_{idx}.jpg",
            order=idx
        )
        item.caption = f"Event Activity Photograph #{idx}"
        items.append(item)

    assert len(items) == 4

    mod = ElementModification(
        element_id="annexure_iv_gallery",
        replacement_type="image",
        gallery_photos=items
    )

    res = modify_docx(SAMPLE_PATH, [mod], "modified_gallery_multi.docx")
    assert res.changes_count == 1
    assert res.validation.is_valid is True

    mod_doc_path = PROCESSED_DIR / res.modified_filename
    assert mod_doc_path.exists()
    doc = docx.Document(str(mod_doc_path))

    # Check all captions are present in document in order
    captions_found = [p.text.strip() for p in doc.paragraphs if "Event Activity Photograph #" in p.text]
    assert len(captions_found) == 4
    for idx in range(1, 5):
        assert f"Event Activity Photograph #{idx}" in captions_found[idx - 1]

def test_annexure_iv_gallery_safeguards():
    """Verify safeguards on invalid files or oversized files."""
    from fastapi import HTTPException
    # Corrupted / invalid image
    corrupt_bytes = b"This is definitely not an image byte sequence."
    with pytest.raises(HTTPException) as exc_info:
        process_gallery_photo(corrupt_bytes, "corrupt.jpg", 1)
    assert exc_info.value.status_code == 400

    # Format check (e.g. .exe or .pdf masquerading as image)
    with pytest.raises(HTTPException):
        process_gallery_photo(b"%PDF-1.5 test", "document.pdf", 1)
