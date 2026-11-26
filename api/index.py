from fastapi import FastAPI

app = FastAPI()

@app.get("/api/health")
def health():
    return {"status": "ok", "message": "Vercel Python is working!"}

@app.get("/api/event-report/suggest-sdg")
def suggest(title: str = ""):
    return {"sdgs": [4, 9]}
