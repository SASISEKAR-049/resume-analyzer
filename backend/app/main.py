"""FastAPI app for the AI Resume Analyzer.

Run:  uvicorn app.main:app --reload --port 8000
"""
import logging
from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool

from . import analyzer, config
from .vectorstore import _client as chroma_client

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")

app = FastAPI(title="AI Resume Analyzer", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
def health():
    return {
        "ok": True,
        "mode": "demo" if config.DEMO_MODE else "openrouter",
        "llm": None if config.DEMO_MODE else config.LLM_MODEL,
        "embeddings": None if config.DEMO_MODE else config.EMBED_MODEL,
        "vectorDb": "chromadb" if chroma_client is not None else "numpy",
    }


@app.post("/api/analyze")
async def analyze(resume: UploadFile = File(...), job_description: str = Form(...)):
    data = await resume.read()
    if len(data) > config.MAX_FILE_MB * 1024 * 1024:
        raise HTTPException(413, f"File too large (max {config.MAX_FILE_MB} MB).")
    try:
        # CPU/network-bound work runs in a thread so the server stays responsive
        return await run_in_threadpool(analyzer.analyze, data, resume.filename or "resume.pdf", job_description[:20000])
    except ValueError as e:
        raise HTTPException(400, str(e))
    except RuntimeError as e:
        raise HTTPException(502, str(e))


class AskBody(BaseModel):
    session_id: str
    question: str = Field(min_length=3, max_length=500)


@app.post("/api/ask")
async def ask(body: AskBody):
    try:
        return await run_in_threadpool(analyzer.ask, body.session_id, body.question)
    except KeyError as e:
        raise HTTPException(404, str(e.args[0]))
    except RuntimeError as e:
        raise HTTPException(502, str(e))


# Serve the built React app (frontend/dist) in production
dist: Path = config.FRONTEND_DIST
if dist.exists():
    app.mount("/assets", StaticFiles(directory=dist / "assets"), name="assets")

    @app.get("/{path:path}")
    def spa(path: str):
        return FileResponse(dist / "index.html")
