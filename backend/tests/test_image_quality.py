import io
import os
import sys
import base64
from pathlib import Path
from PIL import Image
import docx
import pytest

from backend.services.analyzer import analyze_docx
from backend.services.modifier import modify_docx
from backend.models.schemas import ElementModification
from backend.core.config import PROCESSED_DIR

SAMPLE_PATH = Path("sample/Idea to Complete Electronics Product Development Lifecycle report.docx")

def test_high_resolution_jpeg_brochure_replacement_byte_preservation():
    """
    Verify that replacing the brochure with a high-resolution JPEG preserves
    100% of the original image bytes, dimensions, and aspect ratio in the exported DOCX.
    """
    assert SAMPLE_PATH.exists()

    # 1. Create a high-resolution test JPEG image (2400 x 3600 pixels)
    img_w, img_h = 2400, 3600
    img = Image.new("RGB", (img_w, img_h), color=(45, 90, 160))
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=95)
    orig_jpeg_bytes = buf.getvalue()
    orig_size = len(orig_jpeg_bytes)

    # Save to disk as an uploaded file
    file_id = f"test_img_high_res_{orig_size}.jpg"
    test_file_path = PROCESSED_DIR / file_id
    test_file_path.write_bytes(orig_jpeg_bytes)

    # 2. Modify brochure using image_file_id
    mod = ElementModification(
        element_id="annexure_ii_brochure",
        replacement_type="image",
        image_file_id=file_id,
        image_mode="preserve_aspect"
    )

    res = modify_docx(SAMPLE_PATH, [mod], "high_res_jpeg_out.docx")
    assert res.changes_count == 1
    assert res.validation.is_valid is True

    out_file = PROCESSED_DIR / res.modified_filename
    assert out_file.exists()

    # 3. Re-open exported DOCX and extract the image part
    doc = docx.Document(str(out_file))
    rel = doc.part.rels["rId10"]
    extracted_bytes = rel.target_part.blob

    # EXACT BYTE-FOR-BYTE PRESERVATION CHECK
    assert extracted_bytes == orig_jpeg_bytes, (
        f"Image bytes were modified! Original length: {len(orig_jpeg_bytes)}, "
        f"extracted length: {len(extracted_bytes)}"
    )

    # Verify extracted image dimensions & format
    extracted_img = Image.open(io.BytesIO(extracted_bytes))
    assert extracted_img.size == (img_w, img_h), f"Expected {(img_w, img_h)}, got {extracted_img.size}"
    assert extracted_img.format == "JPEG"

    # Verify layout extents: paragraph 55 drawing extents must not exceed original bounding box
    p55 = doc.paragraphs[55]
    drawings = p55._element.xpath(".//w:drawing")
    assert len(drawings) > 0
    extents = drawings[0].xpath(".//wp:extent")
    assert len(extents) > 0
    new_cx = int(extents[0].attrib.get("cx"))
    new_cy = int(extents[0].attrib.get("cy"))

    orig_cx = 5017521
    orig_cy = 7526281
    assert new_cx <= orig_cx
    assert new_cy <= orig_cy

    # Aspect ratio check
    aspect_diff = abs((new_cx / new_cy) - (img_w / img_h))
    assert aspect_diff < 0.005, f"Aspect ratio distorted! Difference: {aspect_diff}"

def test_high_resolution_png_brochure_replacement_byte_preservation():
    """
    Verify that replacing the brochure with a high-resolution PNG preserves
    100% of the original PNG bytes, transparency, and sets correct MIME content type.
    """
    assert SAMPLE_PATH.exists()

    # Create high-resolution PNG image (2000 x 3000 pixels) with alpha
    img_w, img_h = 2000, 3000
    img = Image.new("RGBA", (img_w, img_h), color=(30, 180, 100, 255))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    orig_png_bytes = buf.getvalue()

    file_id = f"test_img_high_res_png_{len(orig_png_bytes)}.png"
    test_file_path = PROCESSED_DIR / file_id
    test_file_path.write_bytes(orig_png_bytes)

    mod = ElementModification(
        element_id="annexure_ii_brochure",
        replacement_type="image",
        image_file_id=file_id,
        image_mode="preserve_aspect"
    )

    res = modify_docx(SAMPLE_PATH, [mod], "high_res_png_out.docx")
    assert res.changes_count == 1
    assert res.validation.is_valid is True

    out_file = PROCESSED_DIR / res.modified_filename
    doc = docx.Document(str(out_file))
    rel = doc.part.rels["rId10"]
    extracted_bytes = rel.target_part.blob

    # EXACT BYTE MATCH
    assert extracted_bytes == orig_png_bytes
    assert rel.target_part.content_type == "image/png"

    extracted_img = Image.open(io.BytesIO(extracted_bytes))
    assert extracted_img.size == (img_w, img_h)
    assert extracted_img.format == "PNG"

def test_no_thumbnail_downscaling_when_both_file_id_and_thumbnail_present():
    """
    REGRESSION TEST: Verify that when the frontend sends both image_file_id (original file)
    and a small thumbnail base64 string, the original high-resolution file is used
    and the thumbnail is NOT used for replacing document image bytes.
    """
    # High-res image
    img = Image.new("RGB", (1800, 2400), color=(200, 100, 50))
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=90)
    high_res_bytes = buf.getvalue()

    file_id = f"test_full_res_{len(high_res_bytes)}.jpg"
    (PROCESSED_DIR / file_id).write_bytes(high_res_bytes)

    # Tiny 180x180 thumbnail base64
    thumb = Image.new("RGB", (180, 180), color=(10, 10, 10))
    thumb_buf = io.BytesIO()
    thumb.save(thumb_buf, format="PNG")
    thumb_b64 = "data:image/png;base64," + base64.b64encode(thumb_buf.getvalue()).decode()

    mod = ElementModification(
        element_id="annexure_ii_brochure",
        replacement_type="image",
        image_file_id=file_id,
        image_base64=thumb_b64,  # Intentionally pass thumbnail base64 to ensure priority
        image_mode="preserve_aspect"
    )

    res = modify_docx(SAMPLE_PATH, [mod], "test_no_downscale_out.docx")
    assert res.changes_count == 1

    out_file = PROCESSED_DIR / res.modified_filename
    doc = docx.Document(str(out_file))
    extracted = doc.part.rels["rId10"].target_part.blob

    # Must match high-res bytes, NOT thumbnail bytes!
    assert extracted == high_res_bytes
    assert extracted != thumb_buf.getvalue()

def test_scaling_modes_maintain_bounds_and_aspect_ratio():
    """Test all 3 scaling modes on a wide landscape image (16:9)."""
    wide_img = Image.new("RGB", (1920, 1080), color=(100, 100, 200))
    buf = io.BytesIO()
    wide_img.save(buf, format="JPEG")
    wide_bytes = buf.getvalue()

    file_id = f"test_wide_{len(wide_bytes)}.jpg"
    (PROCESSED_DIR / file_id).write_bytes(wide_bytes)

    orig_cx = 5017521
    orig_cy = 7526281

    # 1. preserve_aspect mode
    res_aspect = modify_docx(SAMPLE_PATH, [
        ElementModification(
            element_id="annexure_ii_brochure",
            replacement_type="image",
            image_file_id=file_id,
            image_mode="preserve_aspect"
        )
    ], "wide_aspect.docx")
    doc_aspect = docx.Document(str(PROCESSED_DIR / res_aspect.modified_filename))
    d_aspect = doc_aspect.paragraphs[55]._element.xpath(".//w:drawing")[0]
    cx_a = int(d_aspect.xpath(".//wp:extent")[0].attrib["cx"])
    cy_a = int(d_aspect.xpath(".//wp:extent")[0].attrib["cy"])
    assert cx_a <= orig_cx
    assert cy_a <= orig_cy
    assert abs((cx_a / cy_a) - (1920 / 1080)) < 0.01

    # 2. fit mode
    res_fit = modify_docx(SAMPLE_PATH, [
        ElementModification(
            element_id="annexure_ii_brochure",
            replacement_type="image",
            image_file_id=file_id,
            image_mode="fit"
        )
    ], "wide_fit.docx")
    doc_fit = docx.Document(str(PROCESSED_DIR / res_fit.modified_filename))
    d_fit = doc_fit.paragraphs[55]._element.xpath(".//w:drawing")[0]
    cx_f = int(d_fit.xpath(".//wp:extent")[0].attrib["cx"])
    cy_f = int(d_fit.xpath(".//wp:extent")[0].attrib["cy"])
    assert cx_f <= orig_cx
    assert cy_f <= orig_cy
    assert abs((cx_f / cy_f) - (1920 / 1080)) < 0.01

    # 3. preserve_dimensions mode
    res_dim = modify_docx(SAMPLE_PATH, [
        ElementModification(
            element_id="annexure_ii_brochure",
            replacement_type="image",
            image_file_id=file_id,
            image_mode="preserve_dimensions"
        )
    ], "wide_dim.docx")
    doc_dim = docx.Document(str(PROCESSED_DIR / res_dim.modified_filename))
    d_dim = doc_dim.paragraphs[55]._element.xpath(".//w:drawing")[0]
    cx_d = int(d_dim.xpath(".//wp:extent")[0].attrib["cx"])
    cy_d = int(d_dim.xpath(".//wp:extent")[0].attrib["cy"])
    assert cx_d == orig_cx
    assert cy_d == orig_cy

def test_low_resolution_image_does_not_artificially_upscale():
    """
    Verify that low-resolution images preserve their actual bytes
    without applying artificial upscaling, and flag an appropriate review notice.
    """
    small_img = Image.new("RGB", (120, 180), color=(180, 50, 50))
    buf = io.BytesIO()
    small_img.save(buf, format="JPEG")
    small_bytes = buf.getvalue()

    file_id = f"test_small_{len(small_bytes)}.jpg"
    (PROCESSED_DIR / file_id).write_bytes(small_bytes)

    res = modify_docx(SAMPLE_PATH, [
        ElementModification(
            element_id="annexure_ii_brochure",
            replacement_type="image",
            image_file_id=file_id,
            image_mode="preserve_aspect"
        )
    ], "small_out.docx")

    assert res.changes_count == 1
    # Check notice
    review_item = res.review_items[0]
    assert review_item.layout_warning is not None
    assert "lower than original" in review_item.layout_warning
    assert "without artificial upscaling" in review_item.layout_warning

    # Check document bytes: must be the exact small bytes
    doc = docx.Document(str(PROCESSED_DIR / res.modified_filename))
    extracted = doc.part.rels["rId10"].target_part.blob
    assert extracted == small_bytes
