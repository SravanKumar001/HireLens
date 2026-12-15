# HireLens architecture

HireLens has two processes. The React app renders the workspace and sends requests to FastAPI. The API owns authentication, file extraction, matching, scoring and SQLite storage. Local analysis runs in the API process.

## From documents to a report

1. **Input**. A user pastes text, uploads PDF, DOCX or TXT files, or picks a stored resume. The UI shows extracted text before comparison. Editing it clears the stored document ID so the API receives the edited copy. For an unchanged document ID, the API checks ownership and loads the original text itself.
2. **Criteria**. `services/requirements.py` recognizes section headings, lists and common skill aliases. It separates company descriptions and benefits from scored requirements. Preview and analysis share the parser. A category can be required, preferred or unknown.
3. **Passages**. `services/chunking.py` splits the resume into overlapping passages of roughly 700 characters, with page references when available. `services/matching.py` compares canonical skills and other significant words. A shared skill is worth four ranking points, a shared word one. The top three relevant passages per criterion are candidates for evidence.
4. **Assessment**. Local analysis inspects individual excerpts, checks wording and experience durations, then selects the strongest evidence. A statement about learning a tool can be uncertain. `services/analysis.py` attaches quotes, strengths, gaps and next steps.
5. **Score**. `services/scoring.py` divides earned points by the total number of criteria and rounds the percentage to one decimal place. A direct match earns one, a partial match half and all other statuses zero. Required and preferred groups are calculated separately. A group with no criteria has no percentage.
6. **Report**. The API saves the inputs and result together. The report displays evidence and can export a PDF. Local edit suggestions use conservative phrase replacements. Local practice questions use the role requirements and quotes. Editing and interview drafts stay in the browser until the report is closed.

## Optional retrieval and Gemini

The comparison request defaults to `mode="local"`. With explicit Gemini selection and a configured key, the API can also load a cached `all-MiniLM-L6-v2` model. It embeds resume passages and sends the requirement vectors to the report's Chroma collection in a batch. Keyword and semantic results are merged by passage ID. If semantic retrieval is unavailable, keyword results remain usable.

The provider receives a structured set of requirements and evidence. Its output must parse against the response schema. Each requirement ID must be returned exactly once. Direct or partial credit requires an allowed passage ID and a quote found in that passage after whitespace and entity normalization. A second local relevance check rejects unrelated or overconfident matches. These checks cannot establish whether a resume claim is true.

A provider error or unverifiable comparison produces a labelled local report. Optional Gemini editing and interview requests on a Gemini report surface provider errors directly. The backend calculates all percentages.

## Persistence and ownership

| Store | Contents |
| --- | --- |
| SQLite in `backend/database/hirelens.db` | Account details, password hashes, session token hashes, document metadata, extracted text, analysis payloads and reports |
| `backend/uploads/` | Original files stored under generated names |
| `backend/chroma/` | Optional per-analysis vector collections |
| Browser | HttpOnly session cookie, theme preference and transient report edits |

The API scopes report and document operations to the signed-in user. Local reports store cited passages in SQLite so they can be reopened without model dependencies. A report can be deleted separately from the uploaded file. Account deletion removes the account's files, indexes and database records. For an existing vector index, keep the full dependencies installed when removing it.

The Vite development server proxies `/api` to FastAPI. In Compose, Nginx serves the built UI and proxies API traffic. The `hirelens_data` volume mounts at `/data` so a persisted database cannot shadow updated Python modules. The other volumes hold uploads, indexes and the model cache.

## Where to start reading

- [FastAPI routes and orchestration](../backend/main.py)
- [Schemas](../backend/schemas/models.py) and [database operations](../backend/database/db.py)
- [Job parser](../backend/services/requirements.py), [matcher](../backend/services/matching.py) and [report assembly](../backend/services/analysis.py)
- [Local workflow tests](../backend/tests/test_local.py) and [evaluation cases](../backend/services/evaluation.py)
- [Frontend routes and sign-in](../frontend/src/App.jsx), [comparison](../frontend/src/pages/Compare.jsx) and [report](../frontend/src/pages/Results.jsx)
