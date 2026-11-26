import sys
import os
import traceback
from pathlib import Path

# Add project root to sys.path so backend modules are imported cleanly
ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI(title="SEC Report Generator API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

try:
    from backend.routers.event_report_editor import router as event_report_router
    app.include_router(event_report_router)
except Exception as e:
    err_er = traceback.format_exc()
    @app.api_route("/api/event-report/{path:path}", methods=["GET", "POST", "PUT", "DELETE"])
    def err_er_handler(path: str):
        return {"error": "Failed to load event_report_router", "traceback": err_er}

try:
    from backend.routers.documents import router as documents_router
    app.include_router(documents_router)
except Exception as e:
    err_doc = traceback.format_exc()
    @app.api_route("/api/gallery/{path:path}", methods=["GET", "POST", "PUT", "DELETE"])
    @app.api_route("/api/sdg/{path:path}", methods=["GET", "POST", "PUT", "DELETE"])
    def err_doc_handler(path: str):
        return {"error": "Failed to load documents_router", "traceback": err_doc}

try:
    from backend.routers.sample_report import router as sample_report_router
    app.include_router(sample_report_router)
except Exception:
    pass

@app.get("/api/health")
def health():
    return {"status": "healthy", "service": "SEC Report Generator API"}

# Expose Mangum handler for AWS Lambda / Vercel Serverless
try:
    from mangum import Mangum
    handler = Mangum(app, lifespan="off")
except Exception:
    handler = app
