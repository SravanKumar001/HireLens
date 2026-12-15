# HireLens frontend

The workspace uses React, Vite and React Router. See the [project setup](../README.md) for installation and the Windows launcher.

## Run in separate terminals

From the repository root, launch the API in one PowerShell terminal.

```powershell
Set-Location backend
.\.venv\Scripts\python.exe -m uvicorn main:app --reload --host 127.0.0.1 --port 8001
```

Launch Vite in another.

```powershell
Set-Location frontend
npm.cmd ci
npm.cmd run dev -- --host 127.0.0.1 --port 5175 --strictPort
```

Open [the workspace](http://127.0.0.1:5175). Vite proxies `/api` to `http://127.0.0.1:8001`. Set `HIRELENS_API_TARGET` before starting Vite to change the destination. Provider keys belong on the server.

## Main files

- `src/App.jsx` handles sign-in, initial session checks and routing.
- `src/pages/` contains the comparison, report, library, history and account screens.
- `src/components/` contains navigation, document inputs, evidence review and the dashboard. The chart bundle loads when the chart section is opened.
- `src/comparison.js` contains the example and prepares the comparison request.
- `src/workspace.js` centralizes API requests and the authentication context.

## Check changes

Run `npm.cmd test` for request and component tests, `npm.cmd run lint` for linting or `npm.cmd run build` to run the tests and create `dist/`. For a manual check, use **Try an example**, compare the documents and inspect the Python quote under **Evidence**. All five report tabs should be visible at phone width.
