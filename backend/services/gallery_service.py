import io
import uuid
import base64
from pathlib import Path
from typing import List, Dict, Any, Tuple
from fastapi import UploadFile, HTTPException
from PIL import Image, ImageOps

from backend.core.config import (
    PROCESSED_DIR,
    MAX_GALLERY_PHOTO_FILE_SIZE,
    MAX_TOTAL_GALLERY_SIZE,
    MAX_IMAGE_DIMENSION,
    ALLOWED_IMAGE_FORMATS,
)
from backend.core.security import sanitize_filename
from backend.models.schemas import PhotoGalleryItem

def process_gallery_photo(file_bytes: bytes, filename: str, order: int = 0) -> PhotoGalleryItem:
    """
    Validate and process an individual photograph for the Annexure 4 gallery.
    Preserves original high-quality image bytes while generating a separate lightweight thumbnail.
    Handles EXIF orientation and enforces resource safeguards.
    """
    file_size = len(file_bytes)

    # 1. File size safeguard
    if file_size > MAX_GALLERY_PHOTO_FILE_SIZE:
        max_mb = MAX_GALLERY_PHOTO_FILE_SIZE // (1024 * 1024)
        raise HTTPException(
            status_code=400,
            detail=f"File '{filename}' ({round(file_size / (1024*1024), 1)} MB) exceeds the maximum allowed size of {max_mb} MB."
        )

    if file_size == 0:
        raise HTTPException(
            status_code=400,
            detail=f"File '{filename}' is empty."
        )

    # 2. Corrupt image detection & format check
    try:
        raw_im = Image.open(io.BytesIO(file_bytes))
        raw_format = (raw_im.format or "").upper()
        if raw_format not in ALLOWED_IMAGE_FORMATS:
            raise HTTPException(
                status_code=400,
                detail=f"File '{filename}' has unsupported format '{raw_format}'. Allowed formats: PNG, JPG, JPEG."
            )
        # Verify structure
        raw_im.verify()
    except Exception as e:
        if isinstance(e, HTTPException):
            raise e
        raise HTTPException(
            status_code=400,
            detail=f"File '{filename}' is corrupt or cannot be decoded as a valid image: {str(e)}"
        )

    # 3. Reload image after verify() to inspect dimensions and handle EXIF orientation
    im = Image.open(io.BytesIO(file_bytes))
    orig_w, orig_h = im.size

    # Pixel dimensions safeguard
    if orig_w > MAX_IMAGE_DIMENSION or orig_h > MAX_IMAGE_DIMENSION:
        raise HTTPException(
            status_code=400,
            detail=f"Image '{filename}' dimensions ({orig_w}x{orig_h}px) exceed the maximum supported dimension of {MAX_IMAGE_DIMENSION}px."
        )

    # Handle EXIF orientation: check if image has orientation metadata
    bytes_to_save = file_bytes
    has_exif = False
    try:
        exif = im.getexif()
        if exif and 0x0112 in exif and exif[0x0112] != 1:
            has_exif = True
            oriented_im = ImageOps.exif_transpose(im)
            orig_w, orig_h = oriented_im.size
            buf = io.BytesIO()
            fmt = "PNG" if raw_format == "PNG" else "JPEG"
            if fmt == "JPEG":
                oriented_im.convert("RGB").save(buf, format="JPEG", quality=95)
            else:
                oriented_im.save(buf, format="PNG")
            bytes_to_save = buf.getvalue()
    except Exception:
        pass

    # 4. Save to secure processed storage with unique identifier
    clean_name = sanitize_filename(filename or "gallery_photo.jpg")
    file_id = f"gallery_{uuid.uuid4().hex}_{clean_name}"
    target_path = PROCESSED_DIR / file_id
    target_path.write_bytes(bytes_to_save)

    # 5. Generate lightweight thumbnail for UI preview ONLY (never used for DOCX export)
    thumb_im = im.copy()
    try:
        thumb_im = ImageOps.exif_transpose(thumb_im)
    except Exception:
        pass
    thumb_im.thumbnail((220, 220))
    t_buf = io.BytesIO()
    thumb_fmt = "PNG" if raw_format == "PNG" else "JPEG"
    if thumb_fmt == "JPEG":
        thumb_im.convert("RGB").save(t_buf, format="JPEG", quality=85)
    else:
        thumb_im.save(t_buf, format="PNG")
    thumb_b64 = f"data:image/{thumb_fmt.lower()};base64,{base64.b64encode(t_buf.getvalue()).decode('utf-8')}"

    return PhotoGalleryItem(
        image_file_id=file_id,
        filename=clean_name,
        width=orig_w,
        height=orig_h,
        size_bytes=len(bytes_to_save),
        thumbnail=thumb_b64,
        order=order,
    )

async def process_multiple_gallery_photos(
    files: List[UploadFile],
    start_order: int = 0
) -> List[PhotoGalleryItem]:
    """
    Process multiple uploaded photos for Annexure 4 with memory-conscious streaming
    and total upload size safeguards.
    """
    total_bytes = 0
    results: List[PhotoGalleryItem] = []

    for idx, file in enumerate(files):
        content = await file.read()
        total_bytes += len(content)

        if total_bytes > MAX_TOTAL_GALLERY_SIZE:
            max_mb = MAX_TOTAL_GALLERY_SIZE // (1024 * 1024)
            raise HTTPException(
                status_code=400,
                detail=f"Total upload size exceeded the maximum safeguard of {max_mb} MB across photographs."
            )

        item = process_gallery_photo(content, file.filename or f"photo_{idx+1}.jpg", order=start_order + idx)
        results.append(item)

    return results
