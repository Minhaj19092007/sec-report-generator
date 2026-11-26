import io
import pytest
from pathlib import Path
from PIL import Image
from fastapi.testclient import TestClient
import docx

from backend.main import app

client = TestClient(app)
SAMPLE_PATH = Path("sample/Idea to Complete Electronics Product Development Lifecycle report.docx")

def test_full_acceptance_scenario():
    """
    Executes the complete Acceptance Criteria workflow:
    1. Upload / Load sample report.
    2. Analyze real document elements.
    3. Select first logo, event title, event date, drive link, SDG section, brochure, participants list, feedback table.
    4. Provide replacement values & replacement image.
    5. Confirm modifications.
    6. Verify modified document opens and unselected fields remain intact.
    7. Verify download endpoints.
    """
    assert SAMPLE_PATH.exists()

    # Step 1 & 2: Load and analyze document
    with open(SAMPLE_PATH, "rb") as f:
        upload_res = client.post(
            "/api/upload",
            files={"file": (SAMPLE_PATH.name, f, "application/vnd.openxmlformats-officedocument.wordprocessingml.document")}
        )
    assert upload_res.status_code == 200, f"Upload failed: {upload_res.text}"
    analysis = upload_res.json()

    doc_id = analysis["document_id"]
    elements = analysis["elements"]
    assert len(elements) >= 30

    elem_ids = {e["id"] for e in elements}
    assert "cover_logo_first" in elem_ids
    assert "event_title" in elem_ids
    assert "event_date" in elem_ids
    assert "annexure_ii_brochure" in elem_ids
    assert "annexure_iii_participants" in elem_ids
    assert "annexure_v_feedback" in elem_ids
    assert "annexure_vi_drive_link" in elem_ids
    assert "annexure_vii_description" in elem_ids

    # Step 3 & 4: Create a dummy replacement image for logo
    img = Image.new("RGBA", (300, 100), color=(13, 148, 136, 255))
    img_buf = io.BytesIO()
    img.save(img_buf, format="PNG")
    img_bytes = img_buf.getvalue()

    upload_img_res = client.post(
        "/api/upload-image",
        files={"file": ("new_logo.png", img_bytes, "image/png")}
    )
    assert upload_img_res.status_code == 200
    img_data = upload_img_res.json()
    new_logo_id = img_data["image_file_id"]

    # Step 5: Build modifications for selected elements
    modifications = [
        {
            "element_id": "cover_logo_first",
            "replacement_type": "image",
            "image_file_id": new_logo_id,
            "image_mode": "preserve_aspect"
        },
        {
            "element_id": "event_title",
            "replacement_type": "text",
            "text_value": "Future Tech Summit 2026: Electronics & AI Innovation"
        },
        {
            "element_id": "event_date",
            "replacement_type": "date",
            "date_value": "18.12.2026"
        },
        {
            "element_id": "annexure_vi_drive_link",
            "replacement_type": "url",
            "url_value": "https://drive.google.com/drive/folders/future_tech_summit_2026"
        },
        {
            "element_id": "annexure_vii_description",
            "replacement_type": "textarea",
            "text_value": "Future Tech Summit 2026 brings together cutting-edge engineering students to design and deploy modern electronics products."
        },
        {
            "element_id": "annexure_iii_participants",
            "replacement_type": "table",
            "table_value": [
                ["SL.No.", "NAME", "REGISTER NO"],
                ["1", "ARUN KUMAR", "212223040001"],
                ["2", "DIVYA B", "212223040002"],
                ["3", "CHARAN S", "001122334455"]  # Tests string register number with leading zeros
            ]
        },
        {
            "element_id": "annexure_v_feedback",
            "replacement_type": "table",
            "table_value": [
                ["SL.No.", "NAME", "Feedback"],
                ["1", "ARUN KUMAR", "Excellent"],
                ["2", "DIVYA B", "Outstanding"]
            ]
        }
    ]

    # Step 6: Apply modifications
    mod_res = client.post(
        "/api/modify",
        json={"document_id": doc_id, "modifications": modifications}
    )
    assert mod_res.status_code == 200, f"Modification failed: {mod_res.text}"
    mod_data = mod_res.json()

    assert mod_data["changes_count"] == 7
    assert mod_data["validation"]["is_valid"] is True
    assert mod_data["validation"]["file_opens"] is True
    assert mod_data["validation"]["unselected_elements_preserved"] is True
    assert len(mod_data["review_items"]) == 7

    modified_id = mod_data["modified_document_id"]

    # Step 7: Test download DOCX
    dl_res = client.get(f"/api/document/{modified_id}/download")
    assert dl_res.status_code == 200
    assert dl_res.headers["content-type"] == "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    assert "event_report_updated.docx" in dl_res.headers["content-disposition"]
    
    # Verify downloaded bytes open with python-docx
    mod_doc = docx.Document(io.BytesIO(dl_res.content))
    assert len(mod_doc.paragraphs) > 0

    # Verify replaced title and date exist
    full_text = "\n".join([p.text for p in mod_doc.paragraphs])
    assert "Future Tech Summit 2026" in full_text
    assert "18.12.2026" in full_text
    
    # Verify unselected fields are still present
    assert "SAVEETHA ENGINEERING COLLEGE" in full_text
    assert "IDEA LAB INCHARGE" in full_text

    # Verify participant table
    t1 = mod_doc.tables[1]
    assert len(t1.rows) == 4  # 1 header + 3 data rows
    assert t1.rows[1].cells[1].text.strip() == "ARUN KUMAR"
    assert t1.rows[3].cells[2].text.strip() == "001122334455"  # Leading zeros preserved

    # Verify feedback table
    t2 = mod_doc.tables[2]
    assert len(t2.rows) == 3  # 1 header + 2 data rows
    assert t2.rows[1].cells[2].text.strip() == "Excellent"

    # Step 8: Verify raw endpoint for in-browser docx-preview
    raw_res = client.get(f"/api/document/{modified_id}/raw")
    assert raw_res.status_code == 200
    assert len(raw_res.content) > 10000

    print("ALL ACCEPTANCE CRITERIA VERIFIED SUCCESSFULLY.")
