# HireLens Phase Progress

## Phase 1 — Complete project audit

**Status:** Complete.

### Phase 1 re-review — November 19, 2026

- Rechecked the audit file and application behavior at the end of Phase 1; no application-source changes were made during Phase 1.
- Re-ran backend tests: **13 passed, 1 skipped**.
- Re-ran frontend build: **passed**.
- Re-ran Oxlint: **4 warnings**, same unused imports/prop and state-in-effect warning.
- Verified the live frontend returned HTTP 200 and `/api/health` returned `{"status":"ok","service":"HireLens API"}`.
- Ran a synthetic live analysis through the actual API and deleted the test analysis afterward. The JD included a company-overview sentence, required Java/cloud experience, and a preferred Kubernetes certification. The API returned the company-overview sentence as an `unknown` requirement and counted 3 evaluated requirements in the score denominator. This reproduces the reported scoring contamination. The technical requirement was only partial despite direct Java resume evidence; Kubernetes with no resume evidence was not found.
- No tests failed in this review. The live smoke test confirms an implementation defect rather than a test failure.
- No application code was changed during Phase 1; the Phase 2 implementation was separately authorized and is recorded below.

### Repository and architecture

- React 19 + Vite 8 frontend, React Router, Lucide icons, custom CSS, Recharts dependency.
- FastAPI + Pydantic backend with PyMuPDF and python-docx parsing.
- Local sentence-transformers `all-MiniLM-L6-v2` embeddings, ChromaDB retrieval, SQLite JSON persistence, optional Google GenAI SDK.
- Existing UI routes: overview, analysis input, analysis report, history, settings.
- API routes: health, settings, evaluation report, document upload, analysis create/list/read/delete, evidence lookup.
- Dockerfiles, Compose, PowerShell launcher, README, and GitHub Actions workflow exist.

### What currently works (verified)

- PDF, DOCX, and UTF-8 TXT extraction paths exist; extraction rejects empty text.
- Upload checks extension, a 10 MB limit, PDF/DOCX magic bytes, and generated storage names.
- Resume text is chunked, embedded locally, stored per-analysis in ChromaDB, and queried per extracted JD sentence.
- SQLite stores analysis inputs/results and supports list/read/delete.
- A no-key deterministic mode is exposed in the report; Gemini can be configured from `backend/.env`.
- React report supports requirement filtering and an evidence drawer. History supports opening and deleting reports.
- Existing backend test run: **13 passed, 1 skipped** (the live Gemini test is skipped without a key).
- Frontend production build: **passed**.
- Frontend Oxlint: **completed with 4 warnings** (unused imports/prop and a set-state-in-effect warning).
- Docker daemon: **unavailable** in this environment, so container execution was not verified.

### Major analysis and AI problems

1. **JD extraction is still heuristic.** `extract_requirements` splits at punctuation/newlines, filters by length and headings, and marks sentences required based largely on words such as “must” or “required.” It does not robustly classify qualifications, responsibilities, company overview, career benefits, or general prose. Company descriptions and “you can experience…” statements can still enter the score.
2. **Requirement titles remain full sentences.** No normalized short requirement labels or deduplication by meaning; exact-text duplicates alone are removed.
3. **Evidence matching is lexical, not semantic.** Retrieval uses MiniLM vector ranking, but final status uses token overlap with a one-token minimum. A top-ranked passage can therefore be called partial even if the overlap is incidental. No retrieval-distance/quality threshold is applied.
4. **Scoring is misleading for noisy extraction.** All non-uncertain extracted entries count, including irrelevant JD prose. The score therefore inherits extraction errors.
5. **Gemini is not a reliable primary analysis path.** `analyze_documents` catches all generation/JSON errors, silently switches to deterministic results, and still labels reports as successful demo output. This hides outages, invalid output, and rate limits rather than returning an honest error.
6. **Gemini output validation is insufficient.** There is no strict output model used in the response path. Generated evidence strings are accepted without checking they match cited chunk content; a citation ID is only checked against the aggregate retrieved IDs. The generated `supported` status is not forced to have a citation.
7. **Prompt-injection treatment is missing.** Resume and JD content is interpolated into a prompt without an explicit untrusted-document boundary/policy enforcement, and the full JD text is sent alongside retrieved evidence.
8. **Recommendations/questions are generic in demo mode.** The fallback generates stock advice and interview prompts; it does not ground questions in candidate projects or provide tailored difficulty/requirements/answer structure.
9. **Evaluation numbers are not measured retrieval metrics.** `backend/services/evaluation.py` uses substring checks and hard-coded `citation_validity`/`evidence_attribution_accuracy` values; it does not run Chroma retrieval or validate actual citations. The displayed values should not be presented as measured pipeline accuracy.

### UI and report issues

- The interface is a custom React/CSS workspace, not a component system; despite the recent visual refresh, report content remains dense and has no requested Overview/Requirement Match/Skills/Improvements/Interview tabs.
- There is no real dark-mode control, responsive interaction test, or frontend component test.
- Long requirement prose, explanations, suggestions, and question lists are rendered with limited hierarchy; no robust text/HTML entity normalization is applied to extracted content.
- The overview contains an illustrative “72 coverage” sample card. It is not sourced from a real analysis and risks presenting placeholder data as product data.
- Analysis mode and score labels are present, but charts/tabs/status interactions and unsupported empty/error states remain limited.
- `frontend/index.html` still has the title “frontend.”
- Current frontend lint warnings are listed above; no lint gate is configured in CI.

### Persistence, API, and security findings

- SQLite persists JSON blobs and score fields; there are no migrations, user/account model, authentication, user scoping, resume library, report export, or search/filter API.
- The service is intentionally local-only today, but the API has no authentication or access control. Exposing it beyond localhost would expose resumes and analysis data.
- Upload reads up to 10 MB + 1 in memory and checks signatures, but does not deeply validate DOCX archive structure/content type or limit all request-body sizes. Upload response returns the full extracted text.
- Uploaded files are only removed when their document IDs are linked to a deleted analysis. Unused uploads can remain indefinitely; raw pasted text has no corresponding source document.
- Chroma deletion catches and ignores every exception, so a report can be deleted while its evidence collection remains.
- Analysis creation does not explicitly roll back Chroma data if later processing or SQLite persistence fails.
- Evidence lookup collection names use only the first eight characters of an analysis ID; IDs are UUIDs, so collisions are unlikely but not structurally impossible. No ownership check exists.
- Error handling includes broad silent fallbacks in LLM and Chroma cleanup paths. Upload extraction returns exception text to clients.
- CORS allows fixed localhost development ports 5173/5174; Vite’s same-origin proxy uses port 8001 and avoids CORS during the documented local setup.
- No real API key is tracked; `.gitignore` excludes `backend/.env`.

### Test coverage gaps

- Existing tests cover PDF/DOCX extraction, blank PDF, chunk IDs/overlap, simple scoring, a few parser/matcher examples, health/settings, upload extension/signature validation, and evaluation output shape.
- Not covered: upload success/corruption/size enforcement, document isolation, real vector retrieval, citation integrity, company/benefit exclusion, score denominator quality, analysis persistence/list/read/delete end-to-end, file/vector cleanup failures, LLM schema validation/invalid output/rate limits, prompt injection, report rendering, filters/drawer behavior, responsive/accessibility, or browser end-to-end flow.
- Live Gemini test only checks that a response string exists; no configured key was available for a real request during this audit.

### Files changed during Phase 1

- Added this `PHASE_PROGRESS.md` audit record only.
- No application source code was modified.

The Phase 1 next phase was Phase 2. It is now complete, as recorded below.

## Phase 2 — Fix the analysis logic

**Status:** Complete; Phase 3 was started after the user's explicit `CONTINUE`.

### Scope

- Separate requirements from company context, benefits, and general descriptions.
- Classify valid requirements, normalize their display titles, remove duplicates.
- Calculate transparent evidence coverage over requirements only.
- Add focused regression tests and verify actual API behavior.

### Implementation completed

- Replaced the previous “most sentences become requirements” parser with `parse_job_description`, which classifies requirement types as skill, experience, responsibility, education, or certification.
- Added explicit company-information, benefits, and general-description context buckets. These entries are returned separately and do not enter the requirement list or score denominator.
- Added section/header recognition for required qualifications, preferred qualifications, responsibilities, company overviews, benefits, and career/future-profile prose.
- Added normalization for HTML entities and compact requirement labels; exact normalized labels are deduplicated and required classification wins over preferred when the same item appears in both.
- Expanded score output with mandatory and preferred coverage/counts, retaining the transparent supported/partial/not-found weights. Uncertain results are excluded.
- Added Phase 2 regression tests for contextual exclusion, types, categories, short titles, duplicate requirements, HTML entities, and separate coverage calculations.
- Added cases for symbolic language names (`C++`, `C#`), inline required/preferred headers, and protecting parser classifications when Gemini output includes unrecognized company text.
- API retrieval now uses both the short label and source requirement detail.
- Kept parser output authoritative when Gemini is configured: model output cannot add new requirements or change their classification, citations are restricted to retrieved chunks for that requirement, and displayed evidence is read from the cited chunk rather than model-generated text.

### Phase 2 verification

- Backend tests: **18 passed, 1 skipped**.
- Backend `compileall`: **passed**.
- Frontend production build: **passed**; lint still reports the 4 Phase 1 warnings (frontend work is Phase 4).
- Live API test with a synthetic JD:
  - Parsed 3 requirements (experience, education, certification) and 1 technical responsibility.
  - Put company overview, benefits, and future-profile copy into separate context buckets; none entered the score denominator.
  - Returned separate mandatory/preferred coverage and an overall coverage score: overall **50.0%**, mandatory **50.0%**, preferred **0.0%**, with **4** evaluated requirements.
  - Direct Java evidence was supported for the experience requirement; education and preferred Kubernetes certification were marked not found. The Java/microservices responsibility had supporting evidence.
  - Synthetic analysis was deleted after the test.
- Added a mocked LLM regression test proving model output cannot reintroduce a company description as a scored requirement.
- No real Gemini key is configured; Gemini behavior was not evaluated in this phase.

### Files changed in Phase 2

- `backend/services/analysis.py`
- `backend/services/scoring.py`
- `backend/schemas/models.py`
- `backend/main.py`
- `backend/tests/test_core.py`
- `PHASE_PROGRESS.md`

### Remaining issues before / in later phases

- Phase 2 rule-based classification is intentionally not an LLM; nuanced JD language can still be misclassified and requires more representative fixtures.
- Phase 3 implementation and verification are recorded below.
- The current matching status still uses a simple token-overlap policy after vector retrieval; it is not a calibrated semantic entailment judgment.
- UI presentation and tabbed reports remain for Phase 4; no frontend code was changed in Phase 2.
- Phase 4 and later remain gated; do not start without the user's explicit approval.

## Phase 3 — Implement real AI analysis

**Status:** Complete; stopped before Phase 4 pending the user's explicit `CONTINUE`.

### Scope

- Replace silent deterministic fallback with a real, secure Gemini request.
- Use a strict structured JSON contract and validate requirement identity and source quotes/citations.
- Return honest provider/configuration/rate-limit/timeout errors.
- Add mocked automated tests and an optional configured live smoke test.
- Do not redesign the UI in this phase.

### Implementation completed

- Replaced the silent deterministic fallback with Gemini's structured-output Interactions API. The service uses the `google-genai` SDK; the model defaults to the currently documented cost-efficient `gemini-3.5-flash-lite` and can be overridden with `GEMINI_MODEL`.
- Sends only parsed requirement details and the per-requirement retrieved resume excerpts to the provider, with document text treated as untrusted data. Interactions are created with storage disabled.
- Added strict Pydantic response models for role summary, requirement decisions, evidence quotes, strengths, transferable skills, and recommendations.
- Validates exact requirement IDs, requires citations for supported/partial decisions and candidate claims, and checks each quote against the source chunk retrieved for that requirement. Rejects fabricated or out-of-scope citations and non-neutral summaries when no evidence was retrieved.
- Removed generic demo recommendations and interview questions from the production analysis path. Interview questions remain empty until their dedicated phase.
- Added explicit API errors for missing configuration, provider failures, rate limits, timeouts, and invalid output. Failed analyses are not persisted, and their temporary retrieval index is deleted.
- Updated `backend/.env.example` with the configurable model default.

### Phase 3 verification

- Backend tests: **27 passed, 1 skipped**.
- Backend `compileall`: **passed**.
- Frontend production build: **passed**.
- API tests cover a validated mocked report response and the missing-key response (**503**, no report persisted, temporary retrieval data deleted).
- An HTTP mock confirmed that `google-genai` **1.75.0** serialized the request with storage disabled. This checked local serialization only, not live API or schema compatibility; the post-phase verification below later identified and fixed the SDK minimum.
- The optional live Gemini test was **skipped** because `GEMINI_API_KEY` is not configured. No real provider result was generated; a live sample cannot be reported truthfully.
- `git diff --check`: **passed**.

### Files changed in Phase 3

- `backend/services/llm.py`
- `backend/services/analysis.py`
- `backend/schemas/models.py`
- `backend/main.py`
- `backend/.env.example`
- `backend/tests/test_llm.py`
- `backend/tests/test_core.py`
- `backend/tests/test_api.py`
- `backend/tests/test_live_gemini.py`
- `PHASE_PROGRESS.md`

### Remaining limitations

- A real Gemini request and sample response still require a valid backend `GEMINI_API_KEY`, model access, and quota.
- Job-description extraction and vector retrieval retain their Phase 2 rule-based/retrieval limitations; a valid citation guarantees source presence, not perfect semantic entailment.
- The report UI was not part of Phase 3; its adaptation is recorded in Phase 4 below. Interview questions remain intentionally deferred.
- This phase does not implement the gated UI redesign, advanced dashboard, resume edits, interview preparation, accounts/history expansion, or deployment work.

## Later phases

Phases 8–10: pending. Do not start Phase 8 without the user's explicit approval after the Phase 7 report.

## Phase 4 — Completely redesign the UI

**Status:** Complete; stopped before Phase 5 pending the user's explicit `CONTINUE`.

### Scope

- Redesign the existing React interface without changing the backend analysis contract.
- Provide a responsive application shell, accessible theme toggle, and concise tabbed analysis report.
- Show only data available in the Phase 3 analysis response; keep features from later phases out of scope.
- Verify the actual local application at desktop and mobile widths, then stop before Phase 5.

### Implementation completed

- Reworked the app shell with a clearer sidebar, responsive mobile navigation, a persistent light/dark theme toggle, updated typography, spacing, surface colors, focus indicators, and reduced-motion handling.
- Replaced the hard-coded example score on the overview with the latest real saved analysis from the API, including loading, empty, and error states. Removed the nonfunctional search control.
- Reorganized reports into the requested Overview, Requirement Match, Skills & Gaps, AI Improvements, and Interview Preparation tabs. Tabs support arrow-key navigation; requirement filtering includes uncertain results.
- Connected the report panels to the Phase 3 response: AI summary and citations, requirement evidence and source metadata, gaps and transferable skills, and requirement-linked recommendations with facts to verify.
- Added an honest empty state for interviews; this phase does not generate questions. Preserved display of older saved report evidence/recommendations where available.
- Made the evidence drawer a labelled dialog, Escape-dismissible, with focus return and responsive sizing. Updated provider and privacy copy to remove the obsolete deterministic-demo claim.
- Updated the browser title and description in `frontend/index.html`.
- Did not implement charts or the advanced dashboard; those remain in Phase 5.

### Phase 4 verification

- Frontend production build: **passed**.
- Frontend Oxlint: **passed with no warnings**.
- `git diff --check`: **passed** (Git reports only its existing LF-to-CRLF normalization notice for `frontend/index.html`).
- Browser visual and interaction check used the running local app and a synthetic mocked report (not a real Gemini result): report tabs rendered; arrow-key tab selection worked; the evidence dialog opened and closed with Escape and restored focus; AI recommendations and skills rendered; no browser runtime errors remained after reload.
- At a 390 px viewport, the report had no horizontal page overflow. Light/dark switching was verified. A browser screenshot was captured using the synthetic fixture.
- No frontend test runner is configured; verification used the production build, lint, and browser interaction checks.

### Files changed in Phase 4

- `frontend/src/App.jsx`
- `frontend/src/App.css`
- `frontend/src/index.css`
- `frontend/index.html`
- `PHASE_PROGRESS.md`

### Remaining limitations

- The advanced dashboard, mandatory/preferred coverage visualization, and charts are deferred to Phase 5.
- Interview question generation is deferred to Phase 7; the tab currently displays an honest empty state.
- The browser report was rendered with synthetic test data because no Gemini API key is configured; this does not verify a live provider response.
- Authentication, expanded history/library workflows, export, and deployment readiness remain in their later phases.

## Phase 5 — Advanced analysis dashboard

**Status:** Complete; stopped before Phase 6 pending the user's explicit `CONTINUE`.

### Scope

- Present match/evidence coverage, required/preferred coverage, status counts, summary, strengths, critical gaps, and prioritized recommendations from persisted analysis data.
- Make charts and criteria filtering interactive, and explain the scoring method without implying hiring probability or an official ATS score.
- Keep all visuals data-driven; do not add sample values or change backend scoring.

### Implementation completed

- Added the overview dashboard using the saved analysis response for evidence coverage, required/preferred coverage, evidence-status counts, executive summary and its citations, supported strengths, partial/missing-evidence gaps, and prioritized recommendations.
- Added lazy-loaded Recharts visualizations for evidence distribution and required/preferred coverage. The evidence chart's legend and the coverage bars filter the Requirement match tab; coverage metrics, status counts, and gap rows also link to relevant filters.
- Explained the existing scoring weights in the report and clearly labeled the value as evidence coverage, not a hiring probability or official ATS score. No backend scoring behavior was changed.
- Added empty states for unavailable criteria, scores, strengths, gaps, and recommendations. A null or non-numeric coverage value is not displayed as a zero score.
- Limited chart animations to avoid unstable interactive elements and replaced the unverified pie-slice interaction hint with the working legend filter.

### Phase 5 verification

- `cd frontend; npm run build` — passed; Vite produced the production bundle, with Recharts in a separate lazy-loaded chunk.
- `cd frontend; npm run lint` — passed.
- `git diff --check` — passed; Git emitted only a line-ending notice for `frontend/index.html`.
- Browser verification with a synthetic report: both charts rendered; selecting the “No evidence” legend filter opened Requirement match with the matching status active; required-coverage bar filtering was also verified.
- Mobile browser verification at 390px viewport: document width matched the viewport (375px CSS width; no horizontal overflow), both charts rendered, the legend filter worked, and no browser errors or zero-width chart warnings were observed.
- Browser data was synthetic and is not evidence of a live Gemini response.

### Files changed during Phase 5

- `frontend/src/App.jsx`
- `frontend/src/App.css`
- `frontend/src/components/EvidenceCharts.jsx`
- `PHASE_PROGRESS.md`

### Remaining limitations

- No Gemini API key is configured, so live AI analysis and dashboard output from a real provider response remain unverified.
- This phase visualizes the analysis fields already returned and persisted by the backend; it does not add authentication, PDF export, resume editing workflows, or interview question generation.
- Phases 6 and 7 are completed below; Phases 8–10 remain pending and gated on explicit user approval.

## Phase 6 — AI resume improvements

**Status:** Complete. Phase 7 is completed below; Phases 8–10 remain pending.

### Scope

- Generate role-specific revisions for weak resume bullets using real Gemini structured output.
- Show the original and suggested bullet, explanation, related requirement, priority, and facts to verify.
- Let candidates accept, reject, edit, copy, and export only accepted suggestions.
- Never present invented achievements or metrics as verified resume facts.

### Implementation completed

- Added `POST /api/analyses/{analysis_id}/improvements`, which reads the saved resume and analysis, and requests suggestions only for detected resume bullet lines and requirements that have supported or partial evidence.
- Added a strict Pydantic response schema and a dedicated Gemini prompt. The endpoint returns explicit configuration/provider/output errors; it has no deterministic or mock fallback.
- Validates that each original bullet exists in the stored resume and each related requirement is in the saved analysis with evidence. Rejects generated numeric claims, known technology additions, and common unsupported outcome/contribution terms. Original bullets are returned from the saved resume, not trusted from generated text.
- Added an on-demand “Resume Bullet Workshop” with original/suggested comparison, explanation, requirement and fact checks. Accept/reject, edit, copy, and plain-text export work; exports include accepted bullets only.
- Review choices and edits are limited to the current report page session and are not persisted to the analysis. This is disclosed in the UI; durable review history remains out of scope until Phase 8.

### Phase 6 verification

- Backend: `cd backend; .\\.venv\\Scripts\\python -m pytest -q` — **38 passed, 1 skipped** (live Gemini test skipped without a key).
- Backend `compileall` — passed.
- Frontend `npm run build` and `npm run lint` — passed.
- `git diff --check` — passed; Git emitted only the LF-to-CRLF notice for `frontend/index.html`.
- Browser verification used a synthetic report and mocked suggestion response: edited and saved a bullet, accepted one and rejected another, copied the edited text, and verified the exported Blob filename and contents contain only the accepted edited bullet. At a 390px viewport the page had no horizontal overflow; no browser runtime errors occurred.
- Started the updated API separately on port 8002: health returned `ok`, OpenAPI exposed the new route, and a request for a nonexistent analysis returned the expected `404 Analysis not found`. The temporary process was stopped after verification.
- The live backend reports `gemini_configured=False`; no real Gemini suggestion was generated or claimed.

### Files changed during Phase 6

- `backend/schemas/models.py`
- `backend/services/llm.py`
- `backend/services/resume_improvements.py`
- `backend/database/db.py`
- `backend/main.py`
- `backend/tests/test_api.py`
- `backend/tests/test_llm.py`
- `backend/tests/test_resume_improvements.py`
- `frontend/src/App.jsx`
- `frontend/src/App.css`
- `PHASE_PROGRESS.md`

### Remaining limitations

- A live Gemini request requires a valid backend `GEMINI_API_KEY`. Automated tests use controlled mock responses.
- The already-running backend on port 8001 is a non-reloading process and does not have the new route. It was left untouched; restart it from the repository's `backend` directory before using the feature from the existing 5175 frontend.
- Machine checks block several common unsupported additions, but cannot prove semantic truth for every rewrite. Suggestions remain drafts, and candidates must verify every claim before using or exporting them.
- Resume lines without bullet markers or recognized action-led wording may not be selected. The generator is capped at 80 candidate lines per request and 12 returned suggestions.
- Accept/reject decisions and edits are not saved after leaving the report page.
- Phase 7 is completed below; Phases 8–10 remain pending and gated on explicit user approval.

## Phase 7 — AI interview preparation

**Status:** Complete; stopped before Phase 8 pending the user's explicit `CONTINUE`.

### Scope

- Generate technical and behavioral questions based on the saved role requirements, resume evidence, projects, strengths, and gaps.
- Include difficulty, related requirement, why it matters, an answer structure, and technical concepts.
- Avoid generic or unsupported questions and distinguish evidence-backed project discussion from hypothetical gap practice.

### Implementation completed

- Added `POST /api/analyses/{analysis_id}/interview-questions` with structured Gemini output. It sends only requirements from the saved analysis and cited resume passages associated with supported/partial requirements; retrieved source excerpts provide project context.
- Added output validation for requirement IDs, evidence IDs, duplicate/generic questions, both question categories, required technical concepts, and unsupported past-experience prompts for missing or uncertain requirements.
- Replaced the interview tab's empty state with an on-demand generator and structured cards for category, difficulty, question, related requirement, rationale, answer structure, technical concepts, and cited resume evidence.
- Preserved compatibility with older saved string/hint questions. Provider/configuration errors are shown without substituting mock or generic questions.
- Generated questions remain page-session-only and are not saved to the analysis; this is disclosed in the UI.

### Phase 7 verification

- Backend: `cd backend; .\\.venv\\Scripts\\python -m pytest -q` — **45 passed, 1 skipped** (live Gemini test skipped without a key).
- Backend `compileall` — passed.
- Frontend `npm run build` and `npm run lint` — passed.
- `git diff --check` — passed; Git emitted only the LF-to-CRLF notice for `frontend/index.html`.
- Browser verification used a synthetic report and mocked questions: technical, behavioral, and gap-focused questions rendered with evidence, answer structure, and concepts; at 390px the page had no horizontal overflow. A mocked 503 displayed the configuration error and retained existing questions without a fallback.
- Started the updated API separately on port 8002: health returned `ok`, OpenAPI exposed the interview endpoint, and an unknown analysis returned `404 Analysis not found`. The temporary process was stopped after verification.
- No live Gemini questions were generated because the backend reports `gemini_configured=False`.

### Files changed during Phase 7

- `backend/schemas/models.py`
- `backend/services/llm.py`
- `backend/services/interview_preparation.py`
- `backend/main.py`
- `backend/tests/test_api.py`
- `backend/tests/test_llm.py`
- `backend/tests/test_interview_preparation.py`
- `frontend/src/App.jsx`
- `frontend/src/App.css`
- `PHASE_PROGRESS.md`

### Remaining limitations

- A live Gemini request requires a valid backend `GEMINI_API_KEY`; automated tests use controlled mock responses.
- Questions are grounded in extracted requirements and cited resume excerpts, but the model's relevance and answer quality still require candidate review.
- Generated questions are not persisted after leaving the report page.
- The already-running backend on port 8001 is a non-reloading process and does not include the Phase 6 or 7 routes. It was left untouched; restart it from the repository's `backend` directory before using these features from the existing 5175 frontend.
- Phases 8–10 remain pending and gated on explicit user approval.

## Phase 8 — History, accounts, and report export

### Implementation completed

- Added local account registration, login, logout, profile updates, password changes, and account deletion. Passwords are stored as scrypt hashes; session tokens are random, stored as hashes, and delivered in an HTTP-only, seven-day SameSite=Lax cookie.
- Required authentication for upload, analysis, evidence, resume-library, report, and report-generation APIs. Every analysis and document read/update/delete is scoped to the signed-in user.
- Added additive SQLite schema changes for users, sessions, saved-report state, and document ownership. The first registered user claims legacy analyses and associated source documents; pre-existing upload files without report metadata are retained as private legacy records rather than removed.
- Added an account-owned resume library with filename search, reuse in a new analysis, and document removal that leaves existing reports intact.
- Added history search, saved-only filtering, save/unsave, and reanalysis from stored inputs.
- Added PDF report export with report summary, coverage methodology, requirement decisions, and available evidence. Installed Unicode-capable system fonts are used when available; `HIRELENS_PDF_FONT_PATH` can configure one.
- Updated workspace navigation, account/profile/privacy settings, README API and privacy documentation, and this phase record.

### Phase 8 verification

- Backend: **53 passed, 1 skipped** with `pytest -q`; backend compilation passed.
- Frontend: production build and Oxlint both passed.
- Browser verification against isolated API/frontend processes covered account registration/login/logout, DOCX upload, resume-library listing and reuse, profile update, saved/history filtering, and the PDF export request.
- PDF endpoint returned `application/pdf`; tests verified the PDF signature, report content, and CJK text when a CJK font is available.
- Migration was run against a temporary copy of the local database: all **12 existing analyses** were assigned to the first account with payload/result lengths and IDs preserved. All **13 existing upload files** retained their names, sizes, and modification times. The real database and upload files were not migrated or altered during this verification.
- No live Gemini analysis was attempted because `GEMINI_API_KEY` is not configured.

### Files changed during Phase 8

- `backend/database/db.py`
- `backend/main.py`
- `backend/schemas/models.py`
- `backend/services/auth.py`
- `backend/tests/test_accounts.py`
- `backend/tests/test_api.py`
- `backend/tests/test_resume_improvements.py`
- `frontend/src/App.jsx`
- `frontend/src/App.css`
- `frontend/vite.config.js`
- `README.md`
- `PHASE_PROGRESS.md`

### Remaining limitations

- Local accounts do not include email verification, password recovery, or login rate limiting. This local-first server should not be exposed directly to the public internet; enable HTTPS and set `HIRELENS_COOKIE_SECURE=true` when deployed behind TLS.
- Legacy uploads that had no saved-report metadata are preserved and assigned to the first account, but are not listed as reusable resumes until uploaded again with a document type.
- PDF export requires a font with the report's character coverage; configure `HIRELENS_PDF_FONT_PATH` if the operating-system default does not support a language.
- Phase 9 is complete below. Phase 10 (final polish/deployment readiness) remains pending; wait for explicit approval before starting Phase 10.

## Phase 9 — Testing and bug fixing

### Audit corrections

- Changed retrieval collection names to include the full analysis ID, preventing IDs with matching eight-character prefixes from sharing evidence. Legacy collections are now resolved and deleted only when their metadata confirms the exact analysis ID.
- Fixed PDF character offsets and chunking so extracted excerpts keep the correct page citation, including short multi-page PDFs. Invalid chunk-size/overlap settings now fail explicitly instead of risking a non-progressing loop.
- DOCX extraction now includes table cells in document order, along with header and footer text, covering common resume layouts.
- Upload parsing now runs from the received bytes before writing a persistent file. Parser failures return specific client-safe errors, and unsuccessful uploads do not leave partial files behind.
- Login now performs a password hash check for unknown accounts and returns the same generic response for unknown users, incorrect passwords, and malformed stored hashes.

### Phase 9 verification

- Backend: **66 passed, 1 skipped**. The only skip is the live Gemini smoke test because `GEMINI_API_KEY` is not configured.
- Backend Python compilation and `git diff --check` passed.
- Frontend production build and Oxlint passed.
- Automated tests cover same-prefix retrieval isolation and legacy collection ownership, PDF page citations, DOCX table extraction, valid PDF/DOCX persistence, malformed-upload cleanup, file-size limits, empty PDFs, and generic login failures.
- Browser verification used a temporary database and upload/index directories. Account registration completed; the resume library, history, settings, and analysis pages rendered at mobile widths of 375–390px without horizontal overflow. Settings displayed the expected “AI analysis unavailable” state with no page error when Gemini was not configured.
- The browser backend used a minimal local embedding stub only for account/settings UI checks; no analysis was generated. The already-running service on port 8001 was left untouched. Temporary test data and the temporary browser servers were removed/stopped.
- Live Gemini requests and provider-side behavior could not be verified without credentials.

### Files changed during Phase 9

- `backend/main.py`
- `backend/services/auth.py`
- `backend/services/chunking.py`
- `backend/services/extraction.py`
- `backend/services/retrieval.py`
- `backend/tests/test_accounts.py`
- `backend/tests/test_api.py`
- `backend/tests/test_core.py`
- `backend/tests/test_retrieval.py`
- `PHASE_PROGRESS.md`

### Remaining limitations

- Live Gemini analysis remains unverified until a valid `GEMINI_API_KEY` is configured. Automated AI tests use mocks and do not claim to validate provider responses.
- Scanned PDFs still need OCR; the upload flow reports that no readable text was found rather than creating a misleading analysis.
- Local accounts still lack email verification, password recovery, and login rate limiting; this local-first server is not ready to be exposed directly to the public internet.
- The existing local database was not migrated or otherwise modified during Phase 9 browser checks. Phase 8’s migration validation was performed on a temporary database copy.
- Phase 10 is completed below.

## Phase 10 — Final polish and deployment readiness

### Implementation completed

- Removed unused direct dependencies (`axios`, `SQLAlchemy`, and `aiosqlite`) and unused Vite starter/icon assets. Updated `lucide-react` to 1.76.0, the latest compatible release observed during this audit.
- Added Docker build ignores to keep local API keys, databases, uploads, vector indexes, caches, and `node_modules` out of image contexts. Added a persistent model-cache volume, backend health check, health-gated frontend startup, loopback-only host bindings, and configurable Compose ports/cookie security.
- Improved `start.ps1` with prerequisite and port-collision checks plus backend/frontend port parameters. It now reports the service URLs and fails before launching if a requested port is occupied.
- Aligned the example Gemini model with the backend default and documented separate local-backend and Docker environment files. Added root `.env` ignore protection.
- Reworked the README with Windows setup, local and Docker run instructions, provider configuration, privacy limits, test commands, API overview, and contribution-qualified project bullets. Added [docs/ARCHITECTURE.md](./docs/ARCHITECTURE.md) for system flow, storage, security boundaries, and constraints.
- Added frontend linting to GitHub Actions. Existing accessible labels, keyboard-operated report tabs, focus-visible states, reduced-motion handling, and responsive layouts were reviewed; no further UI code change was justified.

### Phase 10 verification

- Backend: **66 passed, 1 skipped** (live Gemini smoke test skipped because `GEMINI_API_KEY` is not configured). Python compilation and `pip check` passed.
- Synthetic evaluation completed: sample size **6**, Recall@3 **0.75**, citation validity **1.0**, evidence attribution accuracy **1.0**, unsupported-claim rate **0.0**. These remain synthetic demonstration metrics, not production accuracy claims.
- Frontend production build, Oxlint, dependency-tree verification, and `npm audit` passed; audit reported **0 vulnerabilities**. `lucide-react` resolves to 1.76.0 and Axios is no longer a direct dependency.
- `docker compose config --quiet` passed. The Windows launcher parsed successfully and rejected an occupied port before starting services. A Docker image build was not run.
- An in-place `npm ci` was blocked because the existing Vite process held a Windows native Rolldown file open. `npm install --no-audit --no-fund` restored the dependency tree; final `npm ls`, build, lint, and audit all passed, and the existing frontend continued to return HTTP 200. That user-owned server was not stopped.
- Existing local database and uploads were not changed. No live Gemini request was attempted.

### Post-phase Gemini verification

- Updated only `GEMINI_MODEL` in the ignored local `backend/.env` to `gemini-3.5-flash-lite`; the API key was not displayed or changed.
- Updated `google-genai` to `>=2.3.0,<3` because Google's current Interactions API documentation requires SDK 2.3.0 or later. Verified with `google-genai 2.34.0`.
- Reduced only the provider-facing JSON Schema constraints that exceeded Gemini's serving-state limit. Pydantic still validates the complete response locally.
- Restarted the backend on port 8001. Health returned `ok`; status reported Gemini configured with `gemini-3.5-flash-lite`.
- Ran a real authenticated analysis through the FastAPI route with synthetic resume/JD text and temporary SQLite/Chroma storage: HTTP 200, Gemini mode, 1 requirement, 1 unique citation, and persisted analysis fetch HTTP 200. Temporary test data was removed.
- Full backend test suite: **67 passed**. Confirmed `backend/.env` is ignored and untracked.

### Files changed during Phase 10

- `.env.example`
- `.gitignore`
- `.github/workflows/ci.yml`
- `README.md`
- `PHASE_PROGRESS.md`
- `backend/.dockerignore`
- `backend/requirements.txt`
- `docker-compose.yml`
- `docs/ARCHITECTURE.md`
- `frontend/.dockerignore`
- `frontend/package.json`
- `frontend/package-lock.json`
- `frontend/public/icons.svg` (removed)
- `frontend/src/assets/hero.png` (removed)
- `frontend/src/assets/react.svg` (removed)
- `frontend/src/assets/vite.svg` (removed)
- `start.ps1`

### Remaining limitations

- Live Gemini analysis was verified once with synthetic data; future requests still depend on the API project's model access, provider availability, and quota.
- The Docker Compose configuration was validated, but the images were not built or deployed.
- The Gemini integration now requires `google-genai>=2.3.0,<3`; version 2.34.0 was verified. SDK major version 3 and later remain unverified.
- Scanned PDFs still require OCR; account recovery, email verification, and login rate limiting are not implemented. Do not expose this local-first server directly to the public internet.
- The first-account migration has only been verified on a temporary database copy. Back up the real database and upload directory before using account setup on an existing installation.
- The project is complete through Phase 10; further changes should be handled as separately scoped work.
