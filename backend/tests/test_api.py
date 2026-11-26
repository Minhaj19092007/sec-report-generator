import pytest
from pathlib import Path
from fastapi.testclient import TestClient
from backend.main import app

client = TestClient(app)
SAMPLE_PATH = Path("sample/Idea to Complete Electronics Product Development Lifecycle report.docx")

def test_health_check():
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json()["status"] == "healthy"

def test_load_sample_document():
    response = client.post("/api/sample/load")
    assert response.status_code == 200
    data = response.json()
    assert data["file_type"] == "docx"
    assert data["summary"]["total_elements"] >= 30
    assert len(data["elements"]) >= 30

def test_upload_invalid_file():
    response = client.post(
        "/api/upload",
        files={"file": ("malicious.exe", b"binary content", "application/octet-stream")}
    )
    assert response.status_code == 400
    assert "Unsupported file format" in response.json()["detail"]

def test_upload_corrupted_docx():
    response = client.post(
        "/api/upload",
        files={"file": ("corrupt.docx", b"PK\x03\x04corrupted-archive", "application/vnd.openxmlformats-officedocument.wordprocessingml.document")}
    )
    assert response.status_code == 400
    assert "Corrupted" in response.json()["detail"] or "not a valid Word" in response.json()["detail"]

def test_parse_csv():
    csv_content = "SL.No.,NAME,REGISTER NO\n1,TEST STUDENT,00123456\n2,SECOND STUDENT,00987654\n"
    response = client.post(
        "/api/parse-csv",
        files={"file": ("participants.csv", csv_content.encode("utf-8"), "text/csv")}
    )
    assert response.status_code == 200
    data = response.json()
    assert data["row_count"] == 3
    assert data["data"][1][2] == "00123456"

def test_full_sample_workflow():
    # 1. Load sample
    load_res = client.post("/api/sample/load")
    assert load_res.status_code == 200
    doc_id = load_res.json()["document_id"]

    # 2. Modify elements
    mod_payload = {
        "document_id": doc_id,
        "modifications": [
            {
                "element_id": "event_title",
                "replacement_type": "text",
                "text_value": "Full-Stack AI Application Development"
            },
            {
                "element_id": "event_date",
                "replacement_type": "date",
                "date_value": "20.10.2026"
            }
        ]
    }
    mod_res = client.post("/api/modify", json=mod_payload)
    assert mod_res.status_code == 200
    mod_data = mod_res.json()
    assert mod_data["changes_count"] == 2
    assert mod_data["validation"]["is_valid"] is True
    mod_id = mod_data["modified_document_id"]

    # 3. Download DOCX
    dl_res = client.get(f"/api/document/{mod_id}/download")
    assert dl_res.status_code == 200
    assert len(dl_res.content) > 10000
