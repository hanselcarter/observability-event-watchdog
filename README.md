# Intelligent Observability & Event Watchdog

A Python-based, API-first observability watchdog. It ingests log files, stores normalized events in SQLite, detects statistical error spikes, simulates alert delivery, generates incident summaries through Gemini or a deterministic local fallback, and presents the workflow in a React dashboard.

## Architecture

```mermaid
flowchart LR
  user[Evaluator browser] --> frontend[React + Vite dashboard<br/>localhost:5173]
  frontend --> proxy[Vite proxy<br/>/api and /health]
  proxy --> backend[FastAPI backend<br/>localhost:8000]
  backend --> sqlite[(SQLite<br/>backend/data/watchdog.db)]
  backend --> uploads[(Uploaded logs<br/>backend/data/uploads)]
  backend -. optional .-> gemini[Gemini API<br/>server-side key only]
  backend -. optional .-> webhook[Simulated webhook URL]
```

The backend owns parsing, persistence, anomaly detection, summaries, and alerts. The frontend reads only API responses through `/api` and `/health`, which keeps secrets server-side and lets Docker use the same route shape as local development.

## Quick Start

Run the full stack with one command:

```bash
docker compose up --build
```

Open:

- Dashboard: `http://localhost:5173`
- API health: `http://localhost:8000/health`
- API docs: `http://localhost:8000/docs`

Stop the stack:

```bash
docker compose down
```

## Local Development

Backend:

```bash
python -m pip install -r backend/requirements.txt
PYTHONPATH=backend uvicorn app.main:app --reload
```

Frontend:

```bash
cd frontend
npm install
npm run dev
```

The Vite dev server proxies `/api` and `/health` to the backend. Outside Docker it targets `http://localhost:8000`; in Docker it targets `http://backend:8000`.

## Environment Variables

Create a local `.env` from `.env.example` when needed. Do not commit `.env`.

| Variable | Purpose | Default |
| --- | --- | --- |
| `DATA_DIR` | Backend data directory | `backend/data` locally, `/app/data` in Docker |
| `UPLOAD_DIR` | Stored upload directory | `backend/data/uploads` |
| `DATABASE_URL` | SQLite database URL | `sqlite:///backend/data/watchdog.db` |
| `ANOMALY_BUCKET_MINUTES` | Detection bucket size | `5` |
| `ANOMALY_LOOKBACK_BUCKETS` | Baseline lookback buckets | `12` |
| `ANOMALY_Z_THRESHOLD` | Z-score threshold | `2.5` |
| `ANOMALY_MIN_ERRORS` | Minimum errors before anomaly creation | `5` |
| `GEMINI_API_KEY` | Optional Gemini incident summaries | empty |
| `GOOGLE_API_KEY` | Alternate Gemini key name | empty |
| `GEMINI_MODEL` | Gemini model name | `gemini-2.5-flash-lite` |
| `SIMULATED_WEBHOOK_URL` | Optional alert delivery target | empty |
| `VITE_API_URL` | Frontend API base path | `/api` |

If neither `GEMINI_API_KEY` nor `GOOGLE_API_KEY` is set, summaries use the deterministic local SRE-style provider.

### Gemini API Verification

Gemini support is optional and runs only on the backend. No API key is committed to the repository.

To verify Gemini summaries:

1. Create or retrieve a Gemini API key from Google AI Studio: https://aistudio.google.com/apikey
2. See Google's Gemini API key docs: https://ai.google.dev/gemini-api/docs/api-key
3. Copy `.env.example` to `.env`.
4. Set either `GEMINI_API_KEY` or `GOOGLE_API_KEY`.
5. Restart the backend or rerun `docker compose up --build`.

The `/health` endpoint reports the active provider as `gemini` when a key is configured, otherwise `local`.

## Demo Walkthrough

1. Start the stack with `docker compose up --build`.
2. Open `http://localhost:5173`.
3. Click `Generate Demo Data`.
4. Review the four status cards and traffic/error chart.
5. Confirm the planted anomaly appears in the anomaly list and alert table.
6. Select the anomaly and click `Generate Summary`.
7. Confirm the summary contains what happened, likely impact, remediation, and investigation commands.
8. Optionally upload one of the files in `backend/sample_logs/`.
9. Click `Run Detection` after upload to scan the new events.
10. Open `http://localhost:8000/docs` to inspect the API.

## API Highlights

| Method | Path | Purpose |
| --- | --- | --- |
| `GET` | `/health` | Service status, version, and active AI provider |
| `POST` | `/api/ingestions/upload` | Upload and parse a log file |
| `POST` | `/api/ingestions/demo` | Generate demo data, reset by default |
| `GET` | `/api/ingestions` | List ingestions |
| `GET` | `/api/events` | List parsed events with filters |
| `POST` | `/api/detect` | Run anomaly detection and alert simulation |
| `GET` | `/api/anomalies` | List detected anomalies |
| `POST` | `/api/anomalies/{id}/summary` | Generate or fetch incident summary |
| `GET` | `/api/alerts` | List simulated alerts |
| `GET` | `/api/summary` | Dashboard totals and health score |
| `GET` | `/api/metrics/timeseries` | Bucketed chart data |

## Testing

Backend:

```bash
python -m pytest backend/app/tests
```

Frontend:

```bash
cd frontend
npm run test
npm run build
```

Compose validation:

```bash
docker compose config
```

## Data Storage

SQLite and uploaded files live under `backend/data/`. That directory is mounted into the backend container and ignored by git. The app auto-creates database tables on startup for the MVP.

## Documentation

- [backend/README.md](backend/README.md) - backend setup and API details
- [frontend/README.md](frontend/README.md) - frontend setup and dashboard notes
