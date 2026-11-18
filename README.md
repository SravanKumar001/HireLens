# HireLens

HireLens is a local-first resume and job-description analysis portfolio application. It extracts PDF/DOCX/TXT documents, chunks and embeds resume text locally, retrieves relevant evidence, calculates an experimental coverage score, and optionally uses Gemini for structured analysis.

## Architecture

```mermaid
flowchart LR
  U[Upload] --> E[Text extraction]
  E --> C[Chunking]
  C --> EMB[Local MiniLM embeddings]
  EMB --> CH[ChromaDB per analysis]
  JD[Job description] --> R[Requirement extraction]
  R --> RET[Semantic retrieval]
  CH --> RET
  RET --> LLM[Gemini, optional]
  RET --> D[Deterministic demo]
  LLM --> JSON[Grounded structured result]
  D --> JSON
  JSON --> UI[React dashboard]
  JSON --> DB[SQLite history]
```

## Windows setup

```powershell
py -3.12 -m venv backend\.venv
.\backend\.venv\Scripts\python -m pip install -r backend\requirements.txt
cd frontend
npm install
cd ..
```

Copy `backend\.env.example` to `backend\.env` and optionally set `GEMINI_API_KEY`.

## Start

```powershell
.\start.ps1
```

In this workspace, the frontend runs at `http://127.0.0.1:5175` and the API at `http://127.0.0.1:8001` because shared-workspace ports 5173/5174/8000 are occupied or reserved.

Manual start:

```powershell
cd backend
.\.venv\Scripts\python -m uvicorn main:app --reload --port 8001
```

```powershell
cd frontend
npm run dev -- --host 127.0.0.1 --port 5175
```

## Gemini

Create a Google AI Studio API key and set it in `backend/.env`:

```text
GEMINI_API_KEY=your_key
GEMINI_MODEL=gemini-2.5-flash
```

Without a key, HireLens explicitly displays deterministic demo analysis. Gemini availability and exact model support depend on the current account/API model catalog.

## Testing

```powershell
cd backend
.\.venv\Scripts\python -m pytest -q
.\.venv\Scripts\python evaluate.py
```

```powershell
cd frontend
npm run build
```

An optional live Gemini smoke test runs only when `GEMINI_API_KEY` is set:

```powershell
cd backend
.\.venv\Scripts\python -m pytest tests/test_live_gemini.py -q
```

## Docker

```powershell
docker compose up --build
```

## Privacy and limitations

- Files are limited to 10 MB and accepted extensions are validated.
- Scanned PDFs are rejected when extraction yields no readable text.
- Gemini mode sends selected resume evidence and excerpts to Google's API; demo mode stays local.
- Coverage is experimental and never a hiring probability.
- Chroma collections and analysis records are isolated by analysis ID.
- Tiny synthetic evaluation fixtures are not a production accuracy claim.
- Scanned PDFs show an OCR-required message instead of pretending extracted text exists.

## API

- `POST /api/documents/upload`
- `POST /api/analyses`
- `GET /api/analyses`
- `GET /api/analyses/{id}`
- `DELETE /api/analyses/{id}`
- `GET /api/analyses/{id}/evidence/{chunk_id}`
- `GET /api/health`
- `GET /api/settings/status`
- `GET /api/evaluation/report`

## Evaluation results

The included synthetic fixture set contains 6 labeled cases. The measured report is:

- Recall@3: `0.75`
- Citation validity: `1.0`
- Evidence attribution accuracy: `1.0`
- Unsupported-claim rate: `0.0`

These are deterministic demonstration metrics, not production-grade accuracy evidence.

## Interview-ready resume bullets

- Built a [technology] feature that [user/problem outcome], reducing [verified metric] by [number].
- Developed and documented a [project type] using [technologies], contributing [specific responsibility] and validating [measured result].
- Investigated [technical problem], implemented [specific solution], and measured [baseline-to-result comparison] with [honest evidence].
