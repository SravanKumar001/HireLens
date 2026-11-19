# Architecture

HireLens is a local-first single-user-per-account web application. The browser handles presentation; the FastAPI service owns document parsing, analysis orchestration, authentication, and persistence. Gemini is an optional remote analysis provider. Semantic embeddings and retrieval run locally.

## Components

| Component | Responsibility |
| --- | --- |
| React, Vite, React Router | Authenticated workspace, upload and analysis flows, history, resume library, settings, and reports. The Vite development server proxies `/api` requests to FastAPI. |
| FastAPI (`backend/main.py`) | Validates requests, enforces account ownership, orchestrates extraction/retrieval/analysis, and exposes the JSON and PDF APIs. |
| Extraction and requirement parsing | Reads PDF, DOCX, and UTF-8 text. PDF page spans are retained for citations; DOCX tables, headers, and footers are included. Job-description parsing separates scored requirements from company context and benefits. |
| Sentence Transformers | Generates local embeddings with `all-MiniLM-L6-v2`. The model is loaded during service startup and cached by the runtime. |
| ChromaDB | Stores resume chunks in a collection named for the complete analysis ID. Queries and evidence lookup are scoped to that analysis. |
| Gemini (`google-genai`) | Optionally evaluates pre-extracted requirements against retrieved excerpts and generates grounded improvements and interview questions. The response is parsed against Pydantic schemas and checked against available evidence before use. |
| SQLite (`backend/database/db.py`) | Stores local users, hashed session tokens, analysis payloads/results, and document metadata. Foreign keys and user-scoped queries protect account data. |
| Filesystem | Stores uploaded source files in `backend/uploads` for local runs. Persistent Docker volumes hold the database, uploads, Chroma data, and Hugging Face model cache. |

## Analysis flow

1. A signed-in user uploads a supported document (PDF, DOCX, or TXT; maximum 10 MB). The API parses the submitted bytes before persisting a file. Empty, malformed, and unsupported documents are rejected with an explicit error.
2. The resume is split into stable chunks. PDF chunks retain page numbers and offsets; extracted DOCX content includes body paragraphs and tables.
3. Resume chunks are embedded locally and stored in an analysis-specific Chroma collection. For each scored job requirement, the retriever selects relevant resume excerpts.
4. The requirement parser separates required, preferred, experience, education, certification, and responsibility items from company and benefits text. Only extracted requirements contribute to coverage.
5. If Gemini is configured, the backend sends the selected requirements and excerpts to the provider. Structured output is schema-validated; candidate-specific quotes must match supplied evidence. If Gemini is unavailable, the API reports an error instead of returning a simulated analysis.
6. Coverage is calculated from requirement decisions: supported = 1, partial = 0.5, not found = 0, and uncertain items are excluded from evaluated coverage. Required and preferred coverage are reported separately where applicable. This experimental metric is not a hiring probability or ATS score.
7. The result and source document references are persisted under the authenticated account. Evidence lookups, saved history, reanalysis, and report export verify ownership.

## Identity and data boundaries

- Passwords use scrypt hashes. Session tokens are random and only their SHA-256 hashes are stored in SQLite.
- The browser receives a seven-day HTTP-only, SameSite=Lax cookie. Set `HIRELENS_COOKIE_SECURE=true` when the service is behind HTTPS.
- Upload and report APIs require authentication and apply owner filters. Evidence retrieval uses a full analysis ID and chunk ID.
- The first registered account claims legacy unowned reports and tracks existing upload files. Back up the local database and upload directory before using account setup on an existing installation.
- Deleting a report removes its stored report and retrieval collection but keeps reusable library documents. Deleting an account removes its sessions, reports, owned document metadata, and source files.
- The local account system has no email verification, password reset, or login rate limiting. It is not a public identity provider.

## Configuration and deployment

For a local Windows run, copy `backend\.env.example` to `backend\.env`. The backend reads `GEMINI_API_KEY` and `GEMINI_MODEL` at startup; process environment variables take precedence. Never place the API key in frontend code or commit an `.env` file.

Docker Compose reads the root `.env` file, forwards provider and cookie settings, publishes configurable host ports, and uses named volumes. Backend and frontend Docker build contexts each have a `.dockerignore` so local keys, uploads, model caches, databases, and `node_modules` are not copied into images. The backend health check waits for application startup before Compose starts the frontend.

In production, terminate TLS at a trusted reverse proxy, set the secure-cookie option, restrict network exposure, and protect the persistent volumes and Gemini key. The current backend is not hardened for direct public exposure. See the [Windows setup and operations guide](../README.md).

## Known constraints

- There is no OCR. Scanned PDFs without selectable text are rejected instead of analyzed as if they were readable.
- Live Gemini behavior depends on an API key, enabled model, provider availability, and quota. Automated tests use controlled clients; they do not prove live provider quality.
- The included retrieval evaluation uses six synthetic examples and is not production accuracy evidence.
- The default embedding model must be downloaded on first startup. Docker persists its cache in a named volume.
- SQLite is suitable for the local-first deployment. A multi-instance public service would need a separate design for shared database, file storage, sessions, rate limits, and operational controls.
