# HireLens

HireLens is a local-first resume and job-description analysis workspace. It extracts PDF, DOCX, and text documents, identifies role requirements, retrieves relevant resume evidence, and can request a structured analysis from Gemini.

The coverage score is an experimental evidence metric—not a hiring probability or an official ATS score. Without a configured Gemini API key, AI analysis fails clearly rather than returning demo results.

## What it does

- Separates job requirements from company context, benefits, and general descriptions.
- Extracts PDF page references and DOCX paragraphs, tables, headers, and footers.
- Embeds and retrieves resume excerpts locally with Sentence Transformers and ChromaDB.
- Connects AI assessments to exact resume quotes and document citations.
- Provides a private local account, resume library, analysis history, interview preparation, resume suggestions, and PDF export.
- Keeps analysis records, uploaded files, and retrieval collections scoped to their owner or analysis.

## Architecture

See [docs/ARCHITECTURE.md](./docs/ARCHITECTURE.md) for the application layers, data flow, storage boundaries, deployment model, and known constraints.

## Windows setup

Prerequisites:

- Windows 10 or later with PowerShell.
- Python 3.12.
- Node.js 24 LTS (npm is included).
- Internet access for package installation and the first local embedding-model download.

From the repository root:

```powershell
py -3.12 -m venv backend\.venv
backend\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
npm ci --prefix frontend
if (-not (Test-Path backend\.env)) { Copy-Item backend\.env.example backend\.env }
```

Edit `backend\.env` and set `GEMINI_API_KEY` to a key from Google AI Studio. `GEMINI_MODEL` defaults to `gemini-3.5-flash-lite`; use a model that is available to your API project. The backend reads this file at startup. Environment variables already set in the process take precedence.

## Run locally

```powershell
.\start.ps1
```

The script opens separate backend and frontend terminals and checks that the virtual environment, npm, and selected ports are available. Defaults are the API at `http://127.0.0.1:8001` and the UI at `http://127.0.0.1:5175`. Choose other free ports if necessary:

```powershell
.\start.ps1 -BackendPort 8011 -FrontendPort 5183
```

First-time startup loads the local embedding model and may take longer than subsequent runs. Stop the two server terminals when finished.

To run either service manually:

```powershell
Set-Location backend
.\.venv\Scripts\python.exe -m uvicorn main:app --reload --host 127.0.0.1 --port 8001
```

```powershell
Set-Location frontend
$env:HIRELENS_API_TARGET = "http://127.0.0.1:8001"
npm run dev -- --host 127.0.0.1 --port 5175
```

The frontend dev server proxies `/api` requests to `HIRELENS_API_TARGET`; set it to the API's actual address when using a non-default port.

## Gemini configuration

Set these in `backend\.env` for a local Windows run:

```dotenv
GEMINI_API_KEY=your_google_ai_studio_key
GEMINI_MODEL=gemini-3.5-flash-lite
```

Keep the key private. Do not commit `.env` files or put the key in frontend code. Analysis sends selected resume excerpts and job requirements to Google's API; do not upload documents unless that processing is acceptable. Provider access, quota, and model availability are controlled by Google; automated tests do not guarantee live provider availability or analysis quality.

## Docker Compose

Docker Compose reads the root `.env` file. Create it from the example (do not use `backend\.env` for Compose):

```powershell
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
notepad .env
docker compose up --build
```

Compose serves the UI on `http://127.0.0.1:5173` and the API on `http://127.0.0.1:8000` by default. Override `HIRELENS_FRONTEND_PORT` or `HIRELENS_API_PORT` in `.env` if those host ports are busy. The backend health check gates frontend startup; the first backend start can take several minutes while the embedding model downloads. Named volumes preserve database, uploads, Chroma data, and the model cache.

For HTTPS deployments, terminate TLS at a trusted reverse proxy and set `HIRELENS_COOKIE_SECURE=true`. Do not expose the development server directly to the public internet.

## Verification

```powershell
Set-Location backend
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe evaluate.py
```

```powershell
Set-Location frontend
npm run lint
npm run build
```

The optional live Gemini smoke test runs only when `GEMINI_API_KEY` is configured:

```powershell
Set-Location backend
.\.venv\Scripts\python.exe -m pytest tests\test_live_gemini.py -q
```

The included six-case evaluation fixture is synthetic. Its retrieval and citation metrics are not a production accuracy claim. Automated AI tests use controlled test responses and do not replace a live provider check.

## Data, privacy, and limitations

- Uploaded files are limited to 10 MB. Scanned PDFs without readable text are rejected; OCR is not included.
- Local embeddings are generated on the machine. Gemini analysis, when enabled, sends selected excerpts to Google.
- Local accounts use scrypt password hashes and HTTP-only session cookies. Email verification, password recovery, and login rate limiting are not implemented.
- This is a local-first application, not a production identity platform. Use a protected network and HTTPS before deployment; configure secure cookies behind TLS.
- The first account created claims existing unowned reports and tracks existing upload files. Back up `backend\database\hirelens.db` and `backend\uploads` before using an existing installation with account setup.
- Deleting a report removes its report record and retrieval index but preserves library resumes. Deleting the account removes that account's saved records and files.
- Coverage describes retrieved evidence only. Missing evidence does not establish that a candidate lacks a skill.
- PDF export depends on available fonts. Set `HIRELENS_PDF_FONT_PATH` to a suitable TTF/TTC font when required.
- No live Gemini response or production-grade scoring accuracy is claimed.

## API overview

Private endpoints require a signed-in local account unless otherwise noted.

| Area | Endpoints |
| --- | --- |
| Status | `GET /api/health`, `GET /api/settings/status`, `GET /api/evaluation/report` |
| Authentication | `GET /api/auth/status`, `POST /api/auth/register`, `POST /api/auth/login`, `POST /api/auth/logout`, `PATCH /api/auth/profile`, `PUT /api/auth/password`, `DELETE /api/auth/account` |
| Documents | `POST /api/documents/upload`, `GET /api/resumes`, `GET /api/resumes/{id}`, `DELETE /api/resumes/{id}` |
| Analysis | `POST /api/analyses`, `GET /api/analyses`, `GET /api/analyses/{id}`, `POST /api/analyses/{id}/reanalyze`, `PATCH /api/analyses/{id}/saved`, `DELETE /api/analyses/{id}` |
| Reports | `GET /api/analyses/{id}/pdf`, `GET /api/analyses/{id}/evidence/{chunk_id}`, `POST /api/analyses/{id}/improvements`, `POST /api/analyses/{id}/interview-questions` |

## Example project bullets

Use only statements that accurately describe your own contribution and that you can explain in an interview. Do not add unverified impact metrics.

- Built a local-first resume and job-description analysis application with React, FastAPI, SQLite, ChromaDB, and an optional Gemini integration.
- Implemented evidence-grounded matching with requirement extraction, local semantic retrieval, and resume citations for supported assessments.
- Added account-scoped report history and resume storage, document parsing, interview preparation, resume suggestions, and PDF export.
