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
    Handles EXIF orientation and enforces resource safeguards. Supports PNG, JPG, JPEG, WEBP, MPO.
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
            # Check filename extension fallback
            ext = Path(filename).suffix.lower()
            if ext not in [".jpg", ".jpeg", ".png", ".webp", ".jfif", ".bmp"]:
                raise HTTPException(
                    status_code=400,
                    detail=f"File '{filename}' has unsupported format '{raw_format}'. Allowed formats: PNG, JPG, JPEG, WEBP."
                )
    except Exception as e:
        if isinstance(e, HTTPException):
            raise e
        raise HTTPException(
            status_code=400,
            detail=f"File '{filename}' is corrupt or cannot be decoded as a valid image: {str(e)}"
        )

    # 3. Handle image orientation, frames (MPO), and dimension safeguards
    try:
        im = Image.open(io.BytesIO(file_bytes))
        # If MPO (Multi-Picture Object from Android/iPhone cameras), seek first frame
        if raw_format == "MPO":
            try:
                im.seek(0)
            except Exception:
                pass

        # Handle EXIF orientation
        try:
            im = ImageOps.exif_transpose(im)
        except Exception:
            pass

        orig_w, orig_h = im.size

        # Pixel dimensions safeguard
        if orig_w > MAX_IMAGE_DIMENSION or orig_h > MAX_IMAGE_DIMENSION:
            raise HTTPException(
                status_code=400,
                detail=f"Image '{filename}' dimensions ({orig_w}x{orig_h}px) exceed the maximum supported dimension of {MAX_IMAGE_DIMENSION}px."
            )

        # Determine target format: Word .docx only supports PNG and JPEG!
        # Convert WEBP, MPO, BMP, etc. to high-quality JPEG
        is_png = raw_format == "PNG" or filename.lower().endswith(".png")
        target_fmt = "PNG" if is_png else "JPEG"

        # Prepare normalized bytes for DOCX insertion
        buf = io.BytesIO()
        if target_fmt == "JPEG":
            if im.mode in ("RGBA", "LA", "P"):
                rgba = im.convert("RGBA")
                bg = Image.new("RGB", rgba.size, (255, 255, 255))
                bg.paste(rgba, mask=rgba.split()[3])
                bg.save(buf, format="JPEG", quality=95)
            elif im.mode != "RGB":
                im.convert("RGB").save(buf, format="JPEG", quality=95)
            else:
                im.save(buf, format="JPEG", quality=95)
        else:
            if im.mode == "CMYK":
                im.convert("RGB").save(buf, format="PNG")
            else:
                im.save(buf, format="PNG")
        bytes_to_save = buf.getvalue()

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=400,
            detail=f"Failed to process image '{filename}': {str(e)}"
        )

    # 4. Save to secure processed storage with unique identifier
    clean_name = sanitize_filename(filename or "gallery_photo.jpg")
    if not (clean_name.lower().endswith(".jpg") or clean_name.lower().endswith(".jpeg") or clean_name.lower().endswith(".png")):
        clean_name = f"{clean_name}.jpg"
    file_id = f"gallery_{uuid.uuid4().hex}_{clean_name}"
    target_path = PROCESSED_DIR / file_id
    target_path.write_bytes(bytes_to_save)

    # 5. Generate lightweight thumbnail for UI preview ONLY (never used for DOCX export)
    try:
        thumb_im = im.copy()
        thumb_im.thumbnail((260, 260))
        t_buf = io.BytesIO()
        if target_fmt == "JPEG":
            if thumb_im.mode in ("RGBA", "LA", "P"):
                rgba = thumb_im.convert("RGBA")
                bg = Image.new("RGB", rgba.size, (255, 255, 255))
                bg.paste(rgba, mask=rgba.split()[3])
                bg.save(t_buf, format="JPEG", quality=85)
            elif thumb_im.mode != "RGB":
                thumb_im.convert("RGB").save(t_buf, format="JPEG", quality=85)
            else:
                thumb_im.save(t_buf, format="JPEG", quality=85)
            thumb_b64 = f"data:image/jpeg;base64,{base64.b64encode(t_buf.getvalue()).decode('utf-8')}"
        else:
            thumb_im.save(t_buf, format="PNG")
            thumb_b64 = f"data:image/png;base64,{base64.b64encode(t_buf.getvalue()).decode('utf-8')}"
    except Exception:
        thumb_b64 = ""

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
    errors: List[str] = []

    for idx, file in enumerate(files):
        try:
            content = await file.read()
            total_bytes += len(content)

            if total_bytes > MAX_TOTAL_GALLERY_SIZE:
                max_mb = MAX_TOTAL_GALLERY_SIZE // (1024 * 1024)
                raise HTTPException(
                    status_code=400,
                    detail=f"Total upload size exceeded the maximum safeguard of {max_mb} MB across photographs."
                )

            item = process_gallery_photo(content, file.filename or f"photo_{idx+1}.jpg", order=start_order + len(results))
            results.append(item)
        except HTTPException as he:
            errors.append(f"{file.filename}: {he.detail}")
        except Exception as e:
            errors.append(f"{file.filename}: {str(e)}")

    if not results and errors:
        raise HTTPException(status_code=400, detail="; ".join(errors))

    return results
