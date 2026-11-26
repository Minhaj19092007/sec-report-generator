import sys
import os
import traceback
from pathlib import Path

# Add project root to sys.path so backend is accessible
ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

# Import main FastAPI application with fallback error diagnostics
try:
    from backend.main import app
except Exception as e:
    from fastapi import FastAPI
    app = FastAPI(title="Backend Startup Diagnostics")
    err_trace = traceback.format_exc()

    @app.api_route("/{full_path:path}", methods=["GET", "POST", "PUT", "DELETE"])
    async def debug_error(full_path: str):
        return {
            "error": "Backend failed to import on Vercel",
            "details": err_trace
        }

# Expose Mangum handler for AWS Lambda / Vercel compatibility
try:
    from mangum import Mangum
    handler = Mangum(app, lifespan="off")
except Exception:
    handler = app
