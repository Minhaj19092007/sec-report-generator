import os
from pathlib import Path
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from backend.routers.documents import router as documents_router
from backend.routers.universal import router as universal_router
from backend.routers.pdf import router as pdf_router
from backend.routers.document_workspace import router as document_workspace_router
from backend.routers.sample_report import router as sample_report_router
from backend.routers.event_report_editor import router as event_report_router

app = FastAPI(
    title="Event Report Editor API",
    description="AI-Assisted Event Report Analysis & Selective Modification System",
    version="1.0.0",
)

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount API Routers
app.include_router(event_report_router)
app.include_router(sample_report_router)
app.include_router(documents_router)
app.include_router(universal_router)
app.include_router(pdf_router)
app.include_router(document_workspace_router)

@app.get("/api/health")
async def health_check():
    return {
        "status": "healthy",
        "service": "Event Report Editor API",
        "version": "1.0.0"
    }

# Mount Frontend Static Files if built
FRONTEND_DIST = Path(__file__).resolve().parent.parent / "frontend" / "dist"
if FRONTEND_DIST.exists():
    assets_dir = FRONTEND_DIST / "assets"
    if assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

    @app.get("/{full_path:path}")
    async def serve_spa(full_path: str):
        # If API route, raise 404
        if full_path.startswith("api/"):
            raise HTTPException(status_code=404, detail="API endpoint not found")
        target_file = FRONTEND_DIST / full_path
        if target_file.is_file():
            return FileResponse(str(target_file))
        return FileResponse(str(FRONTEND_DIST / "index.html"))

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("backend.main:app", host="127.0.0.1", port=8000, reload=True)
