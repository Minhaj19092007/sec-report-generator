import sys
import traceback
from pathlib import Path

# Add project root to sys.path
ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

try:
    from backend.main import app
except Exception as e:
    from fastapi import FastAPI
    app = FastAPI(title="Error Diagnostics")
    err_msg = traceback.format_exc()
    @app.api_route("/{full_path:path}", methods=["GET", "POST", "PUT", "DELETE"])
    async def catch_all(full_path: str):
        return {"error": "Startup exception in backend.main", "details": err_msg}
