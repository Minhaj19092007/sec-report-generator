from fastapi import APIRouter, UploadFile, File, HTTPException
from fastapi.responses import FileResponse
from pathlib import Path
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
import shutil
import logging
import uuid

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/sample-report", tags=["Sample Report"])

BASE_DIR = Path(__file__).resolve().parent.parent.parent
SAMPLE_DOC_PATH = BASE_DIR / "sample" / "Idea to Complete Electronics Product Development Lifecycle report.docx"
OUTPUT_DIR = BASE_DIR / "processed" / "sample_report_edits"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

@router.post("/replace-image")
async def replace_sample_image(image_index: int, file: UploadFile = File(...)):
    if not SAMPLE_DOC_PATH.exists():
        raise HTTPException(status_code=404, detail="Official sample document not found.")
    
    if not file.content_type or not file.content_type.startswith("image/"):
        raise HTTPException(status_code=400, detail="Only image files are allowed.")

    image_bytes = await file.read()
    
    unique_id = uuid.uuid4().hex
    output_path = OUTPUT_DIR / f"edited_sample_{unique_id}.docx"
    shutil.copy(SAMPLE_DOC_PATH, output_path)
    
    try:
        doc = Document(str(output_path))
        image_count = 0
        target_found = False
        
        for para in doc.paragraphs:
            if para._element.xpath('.//w:drawing') or para._element.xpath('.//pic:pic'):
                if image_count == image_index:
                    target_found = True
                    para.clear()
                    
                    temp_img_path = OUTPUT_DIR / f"temp_{unique_id}.png"
                    temp_img_path.write_bytes(image_bytes)
                    
                    run = para.add_run()
                    run.add_picture(str(temp_img_path))
                    
                    temp_img_path.unlink(missing_ok=True)
                    para.alignment = WD_ALIGN_PARAGRAPH.CENTER
                    break
                    
                image_count += 1
                
        if not target_found:
            output_path.unlink(missing_ok=True)
            raise HTTPException(status_code=404, detail=f"Image at index {image_index} not found in document. Total images found: {image_count}")
            
        doc.save(str(output_path))
        
        return {
            "status": "success",
            "message": f"Image {image_index} replaced and center-aligned successfully.",
            "download_url": f"/api/sample-report/download/{output_path.name}"
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Image replacement failed: {str(e)}")
        output_path.unlink(missing_ok=True)
        raise HTTPException(status_code=500, detail=f"Failed to process document: {str(e)}")

@router.get("/download/{filename}")
async def download_edited_sample(filename: str):
    file_path = OUTPUT_DIR / filename
    if not file_path.exists():
        raise HTTPException(status_code=404, detail="File not found")
    return FileResponse(
        path=str(file_path), 
        filename=f"Edited_{filename}",
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    )
