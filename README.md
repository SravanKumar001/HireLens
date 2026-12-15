# HireLens

HireLens compares a resume with a job description. Open any requirement to see the resume passage behind its assessment. The default local mode works without a provider key or a model download.

## Run on Windows

Use Python 3.12 and Node.js 24. Run these commands in PowerShell from the repository root for a fresh checkout.

```powershell
py -3.12 -m venv backend\.venv
.\backend\.venv\Scripts\python.exe -m pip install -r backend\requirements-local.txt
npm.cmd ci --prefix frontend
.\start.ps1
```

On subsequent runs, use `.\start.ps1`. Open [HireLens](http://127.0.0.1:5175) and create a local account. The launcher waits for the [API health check](http://127.0.0.1:8001/api/health) before starting the UI. Press **q** and Enter in the Vite terminal to stop both services.

If a port is busy, run `.\start.ps1 -BackendPort 8011 -FrontendPort 5183` and open [port 5183](http://127.0.0.1:5183). For separate terminals, see [frontend setup](frontend/README.md).

## Try the sample

1. Choose **Try an example**. Both documents are editable.
2. Expand **Review 8 detected criteria** to check what will be scored. For a real job, put one skill per line under **Required skills** and **Preferred skills** when the original formatting is unclear.
3. Choose **Compare documents** in **Local** mode. The sample scores **68.8%**. Five direct matches earn five points. One partial match earns half a point. The other two criteria earn zero. That gives 5.5 points across 8 criteria.
4. Open **Evidence**. Python has a direct quote. The resume mentions Python without giving a duration, so the two-year requirement gets partial credit. Learning Docker is uncertain, and Redis has no evidence.
5. Check **Skills & gaps**, review a wording suggestion under **Resume edits**, generate interview questions or export a PDF. Reports appear in **Reports** automatically. A bookmark adds a report to the bookmarked filter.

## How scoring works

| Evidence status | Points | Meaning |
| --- | ---: | --- |
| Supported | 1 | The passage covers the requested terms or recognized equivalents. |
| Partial | 0.5 | Some evidence exists, but a detail such as duration is missing. |
| No evidence | 0 | No matching passage was found. |
| Uncertain | 0 | The wording needs review, for example a skill still being learned. |

Coverage is the percentage of possible points earned across **all detected criteria**. Required and preferred percentages use their own subsets. Older reports keep their original scores and are labelled **Previous scoring**. Use **Reanalyze** to make a new report.

Treat coverage as a way to inspect written evidence. It cannot predict hiring decisions or reproduce an employer's ATS. The local matcher can miss paraphrases and context, and a keyword alone can overstate proficiency. Check the actual quotes before revising a resume.

## Optional Gemini analysis

The full installation adds the provider SDK, ChromaDB and Sentence Transformers. It is larger than the local installation and is also used for the complete test suite. From the repository root, run the following once.

```powershell
.\backend\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
if (-not (Test-Path backend\.env)) { Copy-Item backend\.env.example backend\.env }
```

Set `GEMINI_API_KEY` in `backend/.env`. Set `GEMINI_MODEL` to a model available to your project if needed. Existing process variables take precedence. Restart HireLens and select **Gemini** for the comparison. Settings shows configuration only. A key can still be rejected or out of quota.

For optional semantic retrieval, run the following once with internet access. The cached model is loaded on demand.

```powershell
Set-Location backend
.\.venv\Scripts\python.exe -m services.embeddings
Set-Location ..
```

Without the cached model, Gemini can use keyword-selected passages. If a comparison fails provider or citation checks, or has over 30 criteria, the report explains why it used local matching. A fallback report stays local on reanalysis.

Gemini mode sends job criteria and selected resume passages, including filenames, to Google. Asking for edits or questions on a Gemini report can send additional resume text. Only use it with documents you have permission to share. Keep secrets out of the frontend and version control.

## Data and limitations

- Upload PDF, DOCX or TXT files up to 10 MB, or paste text. Image-only PDFs need OCR first. Review the extracted text before comparing.
- Comparisons accept up to 150,000 resume characters, 40,000 job-description characters and 100 detected criteria. Empty criteria return a message explaining how to format the job description.
- SQLite stores accounts, sessions and reports, including the text compared. Uploaded files and optional vector indexes are stored separately. Deleting a resume leaves existing report copies in place. Export accepted edits before leaving a report.
- On a database from the older single-user version, the first registered account inherits unassigned records. Use a trusted local machine. The app is intended for local development and demonstrations.
- For a language that the default PDF font cannot render, set `HIRELENS_PDF_FONT_PATH` to a suitable font file before starting the API.

## Verify the project

The smaller installation supports the local integration checks. Use the full dependencies for the complete suite.

```powershell
Set-Location backend
.\.venv\Scripts\python.exe -m pytest -q tests/test_local.py
.\.venv\Scripts\python.exe evaluate.py
# With full dependencies
.\.venv\Scripts\python.exe -m pytest -q
Set-Location ..\frontend
npm.cmd run lint
npm.cmd run build
Set-Location ..
```

The frontend build runs the component tests first. The live provider smoke test is opt-in. With a configured key, set `$env:HIRELENS_LIVE_TEST = "1"` for the test process to include a synthetic request that may count against quota.

The included evaluation uses 20 hand-labelled synthetic queries and ten passages. The current local matcher gets 18 of 20 labels right and retrieves the expected passage in its top three for 15 of 17 queries with evidence. It misses the connection between mentoring and team leadership, and between K8s clusters and container orchestration. These small checks only measure those examples.

## Docker Compose

Run `docker compose up --build` from the root. Compose uses the full dependencies. Open [the UI](http://127.0.0.1:5173) or [the API](http://127.0.0.1:8000/docs). Compose reads optional overrides from the repository root `.env`, separate from `backend/.env`. See [.env.example](.env.example) for the port and model settings. For semantic search, run `docker compose exec backend python -m services.embeddings` once. Named volumes keep data across restarts. Use `docker compose down` to stop.

See [architecture and data flow](docs/ARCHITECTURE.md) for implementation details.
