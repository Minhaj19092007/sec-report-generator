import io
import pytest
from fastapi.testclient import TestClient
from backend.main import app
from backend.tests.test_universal_platform import _create_synthetic_docx_bytes

client = TestClient(app)

def test_universal_api_flow():
    doc_bytes = _create_synthetic_docx_bytes()
    
    # 1. Upload
    resp = client.post(
        "/api/universal/upload",
        files={"file": ("test_synthetic_doc.docx", io.BytesIO(doc_bytes), "application/vnd.openxmlformats-officedocument.wordprocessingml.document")}
    )
    assert resp.status_code == 200, resp.text
    model_data = resp.json()
    session_id = model_data["session_id"]
    assert session_id.startswith("sess_")
    assert model_data["version"] == 0
    assert model_data["summary"]["total_tables"] == 2
    assert model_data["summary"]["total_images"] == 2
    assert model_data["summary"]["total_links"] == 1

    # 2. Get Model
    resp_get = client.get(f"/api/universal/session/{session_id}/model")
    assert resp_get.status_code == 200
    assert resp_get.json()["session_id"] == session_id

    # 3. Natural Language Command Interpretation
    cmd_resp = client.post(
        f"/api/universal/session/{session_id}/command",
        json={"command": "Remove all table rows where Place is Chennai"}
    )
    assert cmd_resp.status_code == 200
    plan = cmd_resp.json()
    assert len(plan["operations"]) == 1
    assert plan["affected_counts"]["rows_affected"] == 3

    # 4. Plan Execution
    exec_resp = client.post(
        f"/api/universal/session/{session_id}/plan/execute",
        json={"plan": plan, "confirmed": True}
    )
    assert exec_resp.status_code == 200
    updated_model = exec_resp.json()
    assert updated_model["version"] == 1
    assert updated_model["can_undo"] is True
    assert len(updated_model["tables"][0]["rows"]) == 3

    # 5. History Endpoint
    hist_resp = client.get(f"/api/universal/session/{session_id}/history")
    assert hist_resp.status_code == 200
    hist_data = hist_resp.json()
    assert hist_data["current_version"] == 1
    assert len(hist_data["history"]) == 2

    # 6. Undo
    undo_resp = client.post(f"/api/universal/session/{session_id}/undo")
    assert undo_resp.status_code == 200
    undo_model = undo_resp.json()
    assert undo_model["version"] == 0
    assert len(undo_model["tables"][0]["rows"]) == 6

    # 7. Redo
    redo_resp = client.post(f"/api/universal/session/{session_id}/redo")
    assert redo_resp.status_code == 200
    redo_model = redo_resp.json()
    assert redo_model["version"] == 1
    assert len(redo_model["tables"][0]["rows"]) == 3

    # 8. Download raw modified & original
    raw_resp = client.get(f"/api/universal/session/{session_id}/raw")
    assert raw_resp.status_code == 200
    assert len(raw_resp.content) > 1000

    orig_resp = client.get(f"/api/universal/session/{session_id}/raw/original")
    assert orig_resp.status_code == 200
    assert len(orig_resp.content) > 1000

    dl_resp = client.get(f"/api/universal/session/{session_id}/download")
    assert dl_resp.status_code == 200
    assert "attachment" in dl_resp.headers.get("content-disposition", "")
