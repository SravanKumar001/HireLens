import os
import shutil
from contextlib import asynccontextmanager
from pathlib import Path
from uuid import uuid4

from fastapi import FastAPI, File, UploadFile, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from database.db import init_db, create_analysis, list_analyses, get_analysis, delete_analysis
from schemas.models import AnalyzeRequest
from services.extraction import extract_document
from services.chunking import chunk_document
from services.embeddings import EmbeddingService
from services.retrieval import RetrievalStore
from services.llm import LLMService
from services.analysis import analyze_documents, extract_requirements
from services.evaluation import run_evaluation

BASE_DIR = Path(__file__).resolve().parent
UPLOAD_DIR = BASE_DIR / "uploads"
CHROMA_DIR = BASE_DIR / "chroma"
MAX_FILE_SIZE = 10 * 1024 * 1024

embedding_service = None
retrieval_store = None
llm_service = LLMService()


@asynccontextmanager
async def lifespan(app: FastAPI):
    global embedding_service, retrieval_store
    init_db()
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    CHROMA_DIR.mkdir(parents=True, exist_ok=True)
    embedding_service = EmbeddingService()
    retrieval_store = RetrievalStore(str(CHROMA_DIR), embedding_service)
    yield


app = FastAPI(title="HireLens API", version="1.0.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173", "http://localhost:5174", "http://127.0.0.1:5174"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
def health():
    return {"status": "ok", "service": "HireLens API"}


@app.get("/api/settings/status")
def settings_status():
    return {
        "gemini_configured": bool(llm_service.api_key),
        "model": llm_service.model,
        "embedding_model": embedding_service.model_name if embedding_service else "all-MiniLM-L6-v2",
    }


@app.get("/api/evaluation/report")
def evaluation_report():
    return run_evaluation()


@app.post("/api/documents/upload")
async def upload_document(file: UploadFile = File(...)):
    if not file.filename:
        raise HTTPException(400, "Filename is required")
    safe_name = Path(file.filename).name
    suffix = Path(safe_name).suffix.lower()
    if suffix not in {".pdf", ".docx", ".txt"}:
        raise HTTPException(400, "Only PDF, DOCX, and TXT files are supported")
    content = await file.read(MAX_FILE_SIZE + 1)
    if len(content) > MAX_FILE_SIZE:
        raise HTTPException(413, "File exceeds the 10 MB limit")
    if suffix == ".pdf" and not content.startswith(b"%PDF-"):
        raise HTTPException(400, "The file is not a valid PDF")
    if suffix == ".docx" and not content.startswith(b"PK"):
        raise HTTPException(400, "The file is not a valid DOCX")
    if suffix == ".txt":
        try:
            content.decode("utf-8")
        except UnicodeDecodeError:
            raise HTTPException(400, "TXT files must use UTF-8 encoding")
    document_id = str(uuid4())
    destination = UPLOAD_DIR / f"{document_id}{suffix}"
    destination.write_bytes(content)
    try:
        extracted = extract_document(str(destination), suffix)
    except Exception as exc:
        destination.unlink(missing_ok=True)
        raise HTTPException(400, f"Could not extract document: {exc}")
    if not extracted["text"].strip():
        destination.unlink(missing_ok=True)
        raise HTTPException(422, "No readable text found. This may be a scanned PDF that needs OCR.")
    return {
        "document_id": document_id,
        "filename": safe_name,
        "type": suffix.lstrip("."),
        "text_preview": extracted["text"][:1000],
        "text": extracted["text"],
        "metadata": extracted["metadata"],
    }


@app.post("/api/analyses")
def analyze(payload: AnalyzeRequest):
    analysis_id = str(uuid4())
    resume_text = payload.resume_text
    jd_text = payload.jd_text
    if not resume_text or not jd_text:
        raise HTTPException(400, "Resume and job description text are required")
    resume_chunks = chunk_document(
        resume_text,
        "resume",
        payload.resume_filename or "resume",
        metadata=payload.resume_metadata,
    )
    jd_chunks = chunk_document(jd_text, "jd", payload.jd_filename or "job-description")
    retrieval_store.index_document(analysis_id, resume_chunks)
    extracted_requirements = extract_requirements(jd_text)
    retrieved_by_requirement = {
        item["requirement"]: retrieval_store.retrieve_for_query(
            analysis_id,
            item["requirement"],
            top_k=3,
        )
        for item in extracted_requirements
    }
    retrieved = []
    seen_ids = set()
    for chunks in retrieved_by_requirement.values():
        for chunk in chunks:
            if chunk["id"] not in seen_ids:
                seen_ids.add(chunk["id"])
                retrieved.append(chunk)
    result = analyze_documents(
        resume_text,
        jd_text,
        resume_chunks,
        jd_chunks,
        retrieved,
        llm_service,
        analysis_id,
        retrieved_by_requirement,
    )
    create_analysis(analysis_id, payload.model_dump(), result)
    return {"analysis_id": analysis_id, **result}


@app.get("/api/analyses")
def analyses():
    return {"analyses": list_analyses()}


@app.get("/api/analyses/{analysis_id}")
def analysis_detail(analysis_id: str):
    result = get_analysis(analysis_id)
    if not result:
        raise HTTPException(404, "Analysis not found")
    return result


@app.delete("/api/analyses/{analysis_id}")
def analysis_delete(analysis_id: str):
    if not delete_analysis(analysis_id):
        raise HTTPException(404, "Analysis not found")
    retrieval_store.delete_analysis(analysis_id)
    return {"deleted": True}


@app.get("/api/analyses/{analysis_id}/evidence/{chunk_id}")
def evidence(analysis_id: str, chunk_id: str):
    chunk = retrieval_store.get_chunk(analysis_id, chunk_id)
    if not chunk:
        raise HTTPException(404, "Evidence chunk not found")
    return chunk
