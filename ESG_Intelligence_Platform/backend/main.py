"""FastAPI backend exposing the same engine as the dashboard. Run: uvicorn backend.main:app --reload"""
import json
from fastapi import FastAPI, HTTPException, UploadFile
from pydantic import BaseModel
from agents import orchestrator, registry
from backend import database as db
from backend.ingestion import save_upload
from backend.questionnaire import default_questions
from backend.schemas import RunRequest

app = FastAPI(title="ESG Sustainability Intelligence API")

@app.get("/health")
def health():
    return {"status": "ok"}

@app.get("/agents")
def agents():
    return [a.describe() for a in registry.load().values()]

@app.post("/documents")
async def upload(file: UploadFile):
    try:
        doc_id, new = save_upload(file.filename or "file", await file.read())
    except Exception as error:
        raise HTTPException(400, str(error))
    return {"document_id": doc_id, "new": new}

@app.post("/runs")
def create_run(request: RunRequest):
    inputs = request.model_dump()
    inputs["questions"] = inputs["questions"] or default_questions()
    return orchestrator.start_run(inputs)

@app.post("/runs/{run_id}/resume")
def resume(run_id: int):
    if not db.query("SELECT id FROM runs WHERE id=?", (run_id,)):
        raise HTTPException(404, "run not found")
    return orchestrator.resume_run(run_id)

@app.get("/runs/{run_id}")
def get_run(run_id: int):
    rows = db.query("SELECT * FROM runs WHERE id=?", (run_id,))
    if not rows:
        raise HTTPException(404, "run not found")
    return {**rows[0], "logs": db.query("SELECT * FROM agent_logs WHERE run_id=?", (run_id,)),
            "answers": [{**a, "evidence": json.loads(a["evidence"])} for a in
                        db.query("SELECT * FROM answers WHERE run_id=?", (run_id,))]}
