from fastapi import APIRouter, UploadFile, File, Form, HTTPException, Body
from fastapi.responses import FileResponse
from typing import List, Optional, Dict, Any
from pydantic import BaseModel
import json
from backend.services.event_report_editor import generate_report, suggest_sdgs, apply_preview_edits

router = APIRouter(prefix="/api/event-report", tags=["Event Report Editor"])

class PreviewEditsRequest(BaseModel):
    report_id: str
    text_replacements: Optional[List[Dict[str, str]]] = []
    deleted_texts: Optional[List[str]] = []
    image_replacements: Optional[List[Dict[str, Any]]] = []
    deleted_images: Optional[List[int]] = []

@router.get("/suggest-sdg")
@router.post("/suggest-sdg")
async def sdg_suggest(title: str = ""):
    return {"sdgs": suggest_sdgs(title)}

@router.post("/generate")
async def generate(
    title: str = Form(...),
    dept: str = Form(""),
    date_from: str = Form(""),
    date_to: str = Form(""),
    program_type: str = Form("Seminar (Offline)"),
    coordinator: str = Form(""),
    speaker_name: str = Form(""),
    speaker_desig: str = Form(""),
    speaker_org: str = Form(""),
    student_coord: str = Form(""),
    faculty_name: str = Form(""),
    faculty_dept: str = Form(""),
    faculty_phone: str = Form(""),
    student_coordinators: str = Form("[]"),
    sdgs: str = Form("[]"),
    sdg_paragraph: str = Form(""),
    pos_text: str = Form(""),
    photo_items: str = Form("[]"),
    boucher: Optional[UploadFile] = File(None),
    photos: Optional[List[UploadFile]] = File(None),
    participants: Optional[UploadFile] = File(None),
    feedback: Optional[UploadFile] = File(None),
):
    try:
        sdg_list = json.loads(sdgs) if sdgs else []
    except Exception:
        sdg_list = []
    try:
        photo_items_list = json.loads(photo_items) if photo_items else []
    except Exception:
        photo_items_list = []
    try:
        student_list = json.loads(student_coordinators) if student_coordinators else []
    except Exception:
        student_list = []
    data = dict(title=title, dept=dept, date_from=date_from, date_to=date_to,
               program_type=program_type, coordinator=coordinator,
               speaker_name=speaker_name, speaker_desig=speaker_desig,
               speaker_org=speaker_org, student_coord=student_coord,
               faculty_name=faculty_name, faculty_dept=faculty_dept,
               faculty_phone=faculty_phone, student_coordinators=student_list,
               sdgs=sdg_list, sdg_paragraph=sdg_paragraph,
               photo_items=photo_items_list, pos_text=pos_text)
    files = {}
    if boucher and boucher.filename:
        files["boucher"] = await boucher.read()
        files["boucher_name"] = boucher.filename
    if photos:
        read_photos = []
        for p in photos:
            if p.filename:
                content = await p.read()
                if content:
                    read_photos.append((content, p.filename))
        if read_photos:
            files["photos"] = read_photos
    if participants and participants.filename:
        files["participants"] = (await participants.read(), participants.filename)
    if feedback and feedback.filename:
        files["feedback"] = (await feedback.read(), feedback.filename)
    try:
        out = generate_report(data, files)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Generation failed: {e}")
    return {"status": "success", "report_id": out.name,
            "preview_url": f"/api/event-report/file/{out.name}",
            "download_url": f"/api/event-report/file/{out.name}"}

@router.post("/apply-preview-edits")
async def apply_edits(req: PreviewEditsRequest):
    try:
        out_file = apply_preview_edits(
            report_id=req.report_id,
            text_replacements=req.text_replacements,
            deleted_texts=req.deleted_texts,
            image_replacements=req.image_replacements,
            deleted_images=req.deleted_images,
        )
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="Original report file not found")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to apply preview edits: {e}")

    return {
        "status": "success",
        "report_id": out_file.name,
        "preview_url": f"/api/event-report/file/{out_file.name}",
        "download_url": f"/api/event-report/file/{out_file.name}",
    }

@router.get("/file/{report_id}")
async def get_file(report_id: str):
    from backend.services.event_report_editor import OUTPUT_DIR
    path = OUTPUT_DIR / report_id
    if not path.exists():
        raise HTTPException(status_code=404, detail="Report not found")
    return FileResponse(str(path), filename=f"Event_Report_{report_id}",
                        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document")
