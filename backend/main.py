import logging
import os
import re
import sqlite3
from contextlib import asynccontextmanager
from importlib.util import find_spec
from pathlib import Path
from uuid import uuid4

import pymupdf
from fastapi import Cookie, Depends, FastAPI, File, Form, HTTPException, Query, Response, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse

from database import db
from database.db import (
    create_analysis,
    create_document,
    delete_analysis,
    delete_document,
    delete_user,
    get_analysis,
    get_analysis_payload,
    get_document,
    get_user,
    get_user_by_email,
    init_db,
    list_analyses,
    list_documents,
    list_user_data_for_deletion,
    set_analysis_saved,
    update_password,
    update_user_profile,
    user_count,
)
from schemas.models import (
    AccountCreateRequest,
    AccountDeleteRequest,
    AnalyzeRequest,
    PreviewRequest,
    LoginRequest,
    PasswordUpdateRequest,
    ProfileUpdateRequest,
    SavedAnalysisRequest,
)
from services import auth as auth_service
from services.analysis import analyze_documents, analyze_locally, parse_job_description
from services.matching import rank_documents
from services.requirements import ROLE_TITLE
from services.practice import editing_suggestions, practice_questions
from services.chunking import chunk_document
from services.evaluation import run_evaluation
from services.extraction import DocumentExtractionError, extract_document
from services.interview_preparation import generate_interview_questions
from services.llm import AIServiceError, LLMService
from services.resume_improvements import generate_resume_bullet_improvements
from services.embeddings import EmbeddingService
from services.retrieval import RetrievalStore

BASE_DIR = Path(__file__).resolve().parent
UPLOAD_DIR = BASE_DIR / "uploads"
CHROMA_DIR = BASE_DIR / "chroma"
MAX_FILE_SIZE = 10 * 1024 * 1024
SESSION_COOKIE = "hirelens_session"

logger = logging.getLogger(__name__)
retrieval_store = None
llm_service = LLMService()


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    CHROMA_DIR.mkdir(parents=True, exist_ok=True)
    yield


app = FastAPI(title="HireLens API", version="1.0.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:5174",
        "http://127.0.0.1:5174",
        "http://localhost:5175",
        "http://127.0.0.1:5175",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _session_cookie_settings():
    return {
        "key": SESSION_COOKIE,
        "httponly": True,
        "secure": os.getenv("HIRELENS_COOKIE_SECURE", "").lower() == "true",
        "samesite": "lax",
        "path": "/",
        "max_age": int(auth_service.SESSION_DURATION.total_seconds()),
    }


def _set_session_cookie(response, user_id):
    response.set_cookie(
        value=auth_service.issue_session(user_id),
        **_session_cookie_settings(),
    )


def _valid_email(value):
    return bool(re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", value.strip()))


def _public_user(user):
    return {
        "id": user["id"],
        "email": user["email"],
        "display_name": user["display_name"],
        "created_at": user.get("created_at"),
    }


def get_current_user(hirelens_session: str | None = Cookie(default=None, alias=SESSION_COOKIE)):
    user = auth_service.authenticate(hirelens_session)
    if not user:
        raise HTTPException(401, "Please sign in to access this workspace")
    return user


def _owned_file_path(value):
    path = Path(value).resolve()
    if path.parent != UPLOAD_DIR.resolve():
        raise HTTPException(500, "Stored document path is outside the upload directory")
    return path


def _analysis_payload_with_owned_documents(payload, user_id):
    updates = {}
    for key, document_type, text_key, filename_key, metadata_key in (
        ("resume_document_id", "resume", "resume_text", "resume_filename", "resume_metadata"),
        ("jd_document_id", "job_description", "jd_text", "jd_filename", None),
    ):
        document_id = getattr(payload, key)
        if not document_id:
            continue
        document = get_document(document_id, user_id)
        if not document or document["document_type"] != document_type:
            raise HTTPException(404, "Selected document not found in your library")
        updates[text_key] = document["extracted_text"]
        updates[filename_key] = document["filename"]
        if metadata_key:
            updates[metadata_key] = document["metadata"]
    return payload.model_copy(update=updates)


def _store():
    global retrieval_store
    if retrieval_store is None:
        retrieval_store = RetrievalStore(str(CHROMA_DIR), None)
    return retrieval_store


def _remove_index(analysis_id, result):
    # Fresh local reports keep their source passages in SQLite only.
    if result and result.get("retrieval_method") == "keywords":
        return
    try:
        _store().delete_analysis(analysis_id)
    except ImportError as exc:
        raise HTTPException(503, "Install the full backend requirements to remove this report's vector index.") from exc


def _role_title(payload):
    if payload.role_title.strip():
        return payload.role_title.strip()
    first = payload.jd_text.strip().splitlines()[0].strip("# []*")
    if ROLE_TITLE.fullmatch(first):
        return re.sub(r"^(role|job title|position)\s*:\s*", "", first, flags=re.I)
    if payload.jd_filename and "." in payload.jd_filename:
        return Path(payload.jd_filename).stem.replace("_", " ")[:100]
    return "Resume review"


def _parse_criteria(text):
    parsed = parse_job_description(text)
    if not parsed["requirements"]:
        raise HTTPException(422, "No requirements found. Add a Requirements heading and list the skills below it.")
    if len(parsed["requirements"]) > 100:
        raise HTTPException(422, "More than 100 criteria found. Keep only the relevant job requirements.")
    return parsed


def _perform_analysis(payload, user_id):
    if not payload.resume_text.strip() or not payload.jd_text.strip():
        raise HTTPException(400, "Resume and job description text are required")
    parsed = _parse_criteria(payload.jd_text)
    requirements = parsed["requirements"]
    analysis_id = str(uuid4())
    chunks = chunk_document(
        payload.resume_text, "resume", payload.resume_filename or "Resume", metadata=payload.resume_metadata,
    )
    local = rank_documents(requirements, chunks)
    notice = ""
    result = None
    indexed = False
    if payload.mode == "gemini":
        if not getattr(llm_service, "api_key", True):
            notice = "Gemini is not configured."
        elif len(requirements) > 30:
            notice = "This job exceeds the 30-criterion limit for a Gemini request."
        else:
            candidates = local
            store = None
            try:
                store = _store()
                if getattr(store, "embedding_service", False) is None:
                    store.embedding_service = EmbeddingService()
                store.index_document(analysis_id, chunks)
                semantic = store.retrieve_batch(analysis_id, requirements)
                candidates = {
                    key: list({c["id"]: c for c in local[key][:1] + semantic.get(key, []) + local[key]}.values())[:3]
                    for key in local
                }
                indexed = True
            except Exception as exc:
                # An optional vector database failure must not block keyword retrieval.
                if store is not None:
                    _discard_index(store, analysis_id)
                logger.info("Semantic retrieval unavailable (%s). Using keyword search.", type(exc).__name__)
                notice = "Semantic search was unavailable. Passages were selected by keyword."
            try:
                result = analyze_documents(
                    payload.resume_text, payload.jd_text, chunks, [], _unique_passages(candidates),
                    llm_service, analysis_id, candidates, parsed_jd=parsed,
                )
                if payload.role_title.strip():
                    result["role_title"] = payload.role_title.strip()
            except AIServiceError as exc:
                notice = exc.public_message
                if indexed:
                    _discard_index(store, analysis_id)
                    indexed = False

    if result is None:
        if notice:
            notice += " This report uses local matching."
        result = analyze_locally(parsed, _role_title(payload), _unique_passages(local), local)
    result["notice"] = notice
    result["retrieval_method"] = "hybrid" if indexed else "keywords"
    result["resume_filename"] = payload.resume_filename
    try:
        # Repeating a fallback report should stay local until the user opts in again.
        create_analysis(analysis_id, {**payload.model_dump(), "mode": result["analysis_mode"]}, result, user_id)
    except Exception:
        if indexed:
            _discard_index(store, analysis_id)
        raise
    return {"analysis_id": analysis_id, **result}


def _discard_index(store, analysis_id):
    try:
        store.delete_analysis(analysis_id)
    except Exception:
        logger.warning("Could not clean up incomplete index %s", analysis_id)


def _unique_passages(groups):
    return list({chunk["id"]: chunk for group in groups.values() for chunk in group}.values())


def _pdf_font():
    configured = os.getenv("HIRELENS_PDF_FONT_PATH")
    if configured:
        font_path = Path(configured).expanduser()
        if not font_path.is_file():
            raise HTTPException(500, "HIRELENS_PDF_FONT_PATH does not point to a font file")
        return pymupdf.Font(fontfile=str(font_path))

    candidates = [
        Path(os.getenv("WINDIR", "C:\\Windows")) / "Fonts" / "YuGothR.ttc",
        Path("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"),
        Path("/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc"),
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
        Path("/System/Library/Fonts/PingFang.ttc"),
        Path("/System/Library/Fonts/Supplemental/Arial Unicode.ttf"),
    ]
    for candidate in candidates:
        if candidate.is_file():
            return pymupdf.Font(fontfile=str(candidate))
    return pymupdf.Font("helv")


def _wrap_pdf_text(value, font, font_size):
    max_width = 500
    lines = []
    for paragraph in str(value).splitlines() or [""]:
        words = paragraph.split()
        if not words:
            lines.append("")
            continue
        if len(words) == 1 and font.text_length(words[0], font_size) > max_width:
            words = list(words[0])
        current = ""
        for word in words:
            if font.text_length(word, font_size) > max_width:
                if current:
                    lines.append(current)
                    current = ""
                for character in word:
                    candidate = current + character
                    if current and font.text_length(candidate, font_size) > max_width:
                        lines.append(current)
                        current = character
                    else:
                        current = candidate
                continue
            candidate = f"{current} {word}".strip()
            if current and font.text_length(candidate, font_size) > max_width:
                lines.append(current)
                current = word
            else:
                current = candidate
        if current:
            lines.append(current)
    return lines


def _pdf_report(result):
    font = _pdf_font()
    document = pymupdf.open()
    page = document.new_page()
    writer = pymupdf.TextWriter(page.rect)
    y = 52

    def add_line(value, size=10, gap=4):
        nonlocal page, writer, y
        printable = str(value)
        if any(
            ord(character) > 127 and not character.isspace() and font.has_glyph(ord(character)) == 0
            for character in printable
        ):
            document.close()
            raise HTTPException(
                422,
                "The available PDF font cannot render all report characters; configure HIRELENS_PDF_FONT_PATH",
            )
        for line in _wrap_pdf_text(printable, font, size):
            if y > 785:
                writer.write_text(page)
                page = document.new_page()
                writer = pymupdf.TextWriter(page.rect)
                y = 52
            if line:
                writer.append((48, y), line, font=font, fontsize=size)
            y += size + gap

    add_line(result.get("role_title") or "Resume analysis", 18, 8)
    add_line(f"Generated: {result.get('created_at', '')}")
    if result.get("scoring_version") == 2:
        add_line(f"Mode: {result['analysis_mode']} | {result['total_requirements']} criteria | "
                 f"{result['uncertain_requirements']} uncertain")
        add_line("All criteria count. Direct matches earn 1 point and partial matches earn half a point.")
        if result.get("notice"):
            add_line(result["notice"])
    add_line(
        f"Evidence coverage: {result.get('evidence_coverage', 0)}% "
        "(experimental metric, not a hiring probability or ATS score)",
        10,
        12,
    )
    add_line("EXECUTIVE SUMMARY", 12, 4)
    add_line(result.get("executive_summary") or "No summary provided.", 10, 10)

    requirements = result.get("requirements") or []
    if requirements:
        add_line("REQUIREMENT REVIEW", 12, 4)
        for item in requirements:
            add_line(
                f"{item.get('status', 'uncertain').replace('_', ' ').upper()} | "
                f"{item.get('requirement', 'Requirement')}",
                10,
                2,
            )
            if item.get("explanation"):
                add_line(item["explanation"], 9, 2)
            for evidence in item.get("evidence_sources", [])[:2]:
                location = f" (page {evidence['page']})" if evidence.get("page") else ""
                add_line(f"Resume evidence{location}: {evidence.get('quote', '')}", 9, 2)
            y += 4

    recommendations = result.get("recommendations") or []
    if recommendations:
        add_line("PRIORITY RECOMMENDATIONS", 12, 4)
        for item in recommendations:
            add_line(f"{item.get('title', 'Recommendation')}: {item.get('suggestion', '')}", 9, 5)

    writer.write_text(page)
    content = document.tobytes()
    document.close()
    return content


@app.get("/api/health")
def health():
    return {"status": "ok", "service": "HireLens API"}


@app.get("/api/auth/status")
def auth_status(hirelens_session: str | None = Cookie(default=None, alias=SESSION_COOKIE)):
    user = auth_service.authenticate(hirelens_session)
    return {
        "setup_complete": user_count() > 0,
        "authenticated": user is not None,
        "user": _public_user(user) if user else None,
    }


@app.post("/api/auth/register", status_code=201)
def register(payload: AccountCreateRequest, response: Response):
    email = payload.email.strip().lower()
    display_name = payload.display_name.strip()
    if not _valid_email(email):
        raise HTTPException(422, "Enter a valid email address")
    if not display_name:
        raise HTTPException(422, "Name cannot be blank")
    user_id = str(uuid4())
    try:
        db.create_user(
            user_id,
            email,
            display_name,
            auth_service.hash_password(payload.password),
        )
    except sqlite3.IntegrityError as exc:
        raise HTTPException(409, "An account with this email already exists") from exc
    user = get_user(user_id)
    _set_session_cookie(response, user_id)
    return {"user": _public_user(user)}


@app.post("/api/auth/login")
def login(payload: LoginRequest, response: Response):
    if not _valid_email(payload.email.strip()):
        raise HTTPException(401, "Email or password is incorrect")
    user = get_user_by_email(payload.email.strip())
    stored_hash = user["password_hash"] if user else auth_service.DUMMY_PASSWORD_HASH
    valid_password = auth_service.verify_password(payload.password, stored_hash)
    if not user or not valid_password:
        raise HTTPException(401, "Email or password is incorrect")
    _set_session_cookie(response, user["id"])
    return {"user": _public_user(user)}


@app.post("/api/auth/logout")
def logout(
    response: Response,
    hirelens_session: str | None = Cookie(default=None, alias=SESSION_COOKIE),
):
    auth_service.revoke_session(hirelens_session)
    response.delete_cookie(
        key=SESSION_COOKIE,
        path="/",
        httponly=True,
        secure=os.getenv("HIRELENS_COOKIE_SECURE", "").lower() == "true",
        samesite="lax",
    )
    return {"logged_out": True}


@app.patch("/api/auth/profile")
def update_profile(payload: ProfileUpdateRequest, user=Depends(get_current_user)):
    email = payload.email.strip().lower()
    display_name = payload.display_name.strip()
    if not _valid_email(email):
        raise HTTPException(422, "Enter a valid email address")
    if not display_name:
        raise HTTPException(422, "Name cannot be blank")
    try:
        if not update_user_profile(user["id"], email, display_name):
            raise HTTPException(404, "Account not found")
    except sqlite3.IntegrityError as exc:
        raise HTTPException(409, "An account with this email already exists") from exc
    return {"user": _public_user(get_user(user["id"]))}


@app.put("/api/auth/password")
def change_password(payload: PasswordUpdateRequest, user=Depends(get_current_user)):
    stored = get_user_by_email(user["email"])
    if not stored or not auth_service.verify_password(payload.current_password, stored["password_hash"]):
        raise HTTPException(403, "Current password is incorrect")
    update_password(user["id"], auth_service.hash_password(payload.new_password))
    return {"updated": True}


@app.delete("/api/auth/account")
def remove_account(
    payload: AccountDeleteRequest,
    response: Response,
    user=Depends(get_current_user),
):
    stored = get_user_by_email(user["email"])
    if not stored or not auth_service.verify_password(payload.password, stored["password_hash"]):
        raise HTTPException(403, "Password is incorrect")
    if not get_user(user["id"]):
        raise HTTPException(404, "Account not found")
    deletion = list_user_data_for_deletion(user["id"])
    paths = [_owned_file_path(path) for path in deletion["document_paths"]]
    for analysis_id in deletion["analysis_ids"]:
        _remove_index(analysis_id, get_analysis(analysis_id, user["id"]))
    removed = delete_user(user["id"])
    for path in paths:
        path.unlink(missing_ok=True)
    response.delete_cookie(
        key=SESSION_COOKIE,
        path="/",
        httponly=True,
        secure=os.getenv("HIRELENS_COOKIE_SECURE", "").lower() == "true",
        samesite="lax",
    )
    return {"deleted": True, "removed_analyses": len(removed["analysis_ids"])}


@app.get("/api/settings/status")
def settings_status():
    return {
        "gemini_configured": bool(llm_service.api_key and find_spec("google") and find_spec("google.genai")),
        "model": llm_service.model,
        "embedding_model": EmbeddingService.model_name,
        "default_mode": "local",
    }


@app.get("/api/evaluation/report")
def evaluation_report():
    return run_evaluation()


@app.post("/api/documents/upload")
async def upload_document(
    file: UploadFile = File(...),
    document_type: str = Form("resume"),
    user=Depends(get_current_user),
):
    if document_type not in {"resume", "job_description"}:
        raise HTTPException(400, "Document type must be resume or job_description")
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
        except UnicodeDecodeError as exc:
            raise HTTPException(400, "TXT files must use UTF-8 encoding") from exc

    document_id = str(uuid4())
    destination = UPLOAD_DIR / f"{document_id}{suffix}"
    stored = False
    try:
        try:
            extracted = extract_document(content, suffix)
        except DocumentExtractionError as exc:
            raise HTTPException(400, str(exc)) from exc
        if not extracted["text"].strip():
            raise HTTPException(422, "No readable text found. This may be a scanned PDF that needs OCR.")
        destination.write_bytes(content)
        create_document({
            "id": document_id,
            "user_id": user["id"],
            "document_type": document_type,
            "filename": safe_name,
            "extension": suffix,
            "extracted_text": extracted["text"],
            "metadata": extracted["metadata"],
            "storage_path": str(destination),
        })
        stored = True
    finally:
        if not stored and destination.exists():
            destination.unlink(missing_ok=True)
    return {
        "document_id": document_id,
        "filename": safe_name,
        "type": suffix.lstrip("."),
        "text_preview": extracted["text"][:1000],
        "text": extracted["text"],
        "metadata": extracted["metadata"],
    }


@app.get("/api/resumes")
def resumes(
    search: str = Query(default="", max_length=120),
    user=Depends(get_current_user),
):
    return {"resumes": list_documents(user["id"], "resume", search)}


@app.get("/api/resumes/{document_id}")
def resume_detail(document_id: str, user=Depends(get_current_user)):
    document = get_document(document_id, user["id"])
    if not document or document["document_type"] != "resume":
        raise HTTPException(404, "Resume not found")
    return {
        "id": document["id"],
        "document_type": document["document_type"],
        "filename": document["filename"],
        "extension": document["extension"],
        "extracted_text": document["extracted_text"],
        "metadata": document["metadata"],
        "created_at": document["created_at"],
    }


@app.delete("/api/resumes/{document_id}")
def resume_delete(document_id: str, user=Depends(get_current_user)):
    document = get_document(document_id, user["id"])
    if not document or document["document_type"] != "resume":
        raise HTTPException(404, "Resume not found")
    path = _owned_file_path(document["storage_path"]) if document["storage_path"] else None
    if path:
        path.unlink(missing_ok=True)
    delete_document(document_id, user["id"])
    return {"deleted": True}


@app.post("/api/requirements/preview")
def preview(payload: PreviewRequest, user=Depends(get_current_user)):
    return {"requirements": _parse_criteria(payload.jd_text)["requirements"]}


@app.post("/api/analyses")
def analyze(payload: AnalyzeRequest, user=Depends(get_current_user)):
    if not payload.resume_text or not payload.jd_text:
        raise HTTPException(400, "Resume and job description text are required")
    validated_payload = _analysis_payload_with_owned_documents(payload, user["id"])
    return _perform_analysis(validated_payload, user["id"])


@app.get("/api/analyses")
def analyses(
    search: str = Query(default="", max_length=120),
    saved_only: bool = False,
    user=Depends(get_current_user),
):
    return {"analyses": list_analyses(user["id"], search, saved_only)}


@app.get("/api/analyses/{analysis_id}")
def analysis_detail(analysis_id: str, user=Depends(get_current_user)):
    result = get_analysis(analysis_id, user["id"])
    if not result:
        raise HTTPException(404, "Analysis not found")
    return result


@app.post("/api/analyses/{analysis_id}/reanalyze")
def reanalyze(analysis_id: str, user=Depends(get_current_user)):
    payload_data = get_analysis_payload(analysis_id, user["id"])
    if not payload_data:
        raise HTTPException(404, "Analysis not found")
    payload = AnalyzeRequest.model_validate(payload_data)
    return _perform_analysis(payload, user["id"])


@app.patch("/api/analyses/{analysis_id}/saved")
def save_analysis(
    analysis_id: str,
    payload: SavedAnalysisRequest,
    user=Depends(get_current_user),
):
    if not set_analysis_saved(analysis_id, user["id"], payload.is_saved):
        raise HTTPException(404, "Analysis not found")
    return {"is_saved": payload.is_saved}


@app.get("/api/analyses/{analysis_id}/pdf")
def analysis_pdf(analysis_id: str, user=Depends(get_current_user)):
    result = get_analysis(analysis_id, user["id"])
    if not result:
        raise HTTPException(404, "Analysis not found")
    content = _pdf_report(result)
    return StreamingResponse(
        iter([content]),
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="HireLens-{analysis_id}.pdf"'},
    )


@app.post("/api/analyses/{analysis_id}/improvements")
def resume_bullet_improvements(analysis_id: str, user=Depends(get_current_user)):
    result = get_analysis(analysis_id, user["id"])
    if not result:
        raise HTTPException(404, "Analysis not found")
    payload = get_analysis_payload(analysis_id, user["id"])
    if not payload:
        raise HTTPException(404, "Analysis source data not found")
    if result.get("analysis_mode") == "local":
        return {"improvements": editing_suggestions(payload.get("resume_text", ""), result["requirements"])}
    try:
        improvements = generate_resume_bullet_improvements(
            payload.get("resume_text", ""),
            result.get("requirements", []),
            llm_service,
        )
    except AIServiceError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.public_message) from exc
    return {"improvements": improvements}


@app.post("/api/analyses/{analysis_id}/interview-questions")
def interview_questions(analysis_id: str, user=Depends(get_current_user)):
    result = get_analysis(analysis_id, user["id"])
    if not result:
        raise HTTPException(404, "Analysis not found")
    if result.get("analysis_mode") == "local":
        return {"interview_questions": practice_questions(result["requirements"])}
    try:
        questions = generate_interview_questions(result, llm_service)
    except AIServiceError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.public_message) from exc
    return {"interview_questions": questions}


@app.delete("/api/analyses/{analysis_id}")
def analysis_delete(analysis_id: str, user=Depends(get_current_user)):
    result = get_analysis(analysis_id, user["id"])
    if not result:
        raise HTTPException(404, "Analysis not found")
    _remove_index(analysis_id, result)
    if not delete_analysis(analysis_id, user["id"]):
        raise HTTPException(404, "Analysis not found")
    return {"deleted": True}


@app.get("/api/analyses/{analysis_id}/evidence/{chunk_id}")
def evidence(analysis_id: str, chunk_id: str, user=Depends(get_current_user)):
    result = get_analysis(analysis_id, user["id"])
    if not result:
        raise HTTPException(404, "Analysis not found")
    chunk = next((item for item in result.get("retrieved_evidence", []) if item["id"] == chunk_id), None)
    if not chunk and result.get("retrieval_method") != "keywords":
        chunk = _store().get_chunk(analysis_id, chunk_id)
    if not chunk:
        raise HTTPException(404, "Evidence chunk not found")
    return chunk
