# Backend

FastAPI backend for the Intelligent Observability & Event Watchdog. It owns log ingestion, parsing, SQLite persistence, anomaly detection, simulated alert delivery, and incident summary generation.

## Setup

From the repository root:

```bash
python -m pip install -r backend/requirements.txt
PYTHONPATH=backend uvicorn app.main:app --reload
```

The API starts on `http://localhost:8000`.

Docker:

```bash
docker compose up --build backend
```

## Configuration

The backend reads `.env` through `pydantic-settings`. Local defaults are defined in `backend/app/config.py`, and `.env.example` documents the full planned surface.

| Variable | Purpose |
| --- | --- |
| `DATA_DIR` | Base directory for SQLite and uploads |
| `UPLOAD_DIR` | Stored upload directory |
| `DATABASE_URL` | SQLAlchemy SQLite URL |
| `ANOMALY_BUCKET_MINUTES` | Detection bucket size |
| `ANOMALY_LOOKBACK_BUCKETS` | Baseline lookback buckets |
| `ANOMALY_Z_THRESHOLD` | Z-score anomaly threshold |
| `ANOMALY_MIN_ERRORS` | Minimum errors required to create an anomaly |
| `GEMINI_API_KEY` | Optional Gemini key |
| `GOOGLE_API_KEY` | Alternate Gemini key name |
| `GEMINI_MODEL` | Gemini model, default `gemini-2.5-flash-lite` |
| `SIMULATED_WEBHOOK_URL` | Optional alert webhook target |

API keys stay server-side. The frontend only receives the active provider label from `/health` and `/api/summary`.

## API Endpoints

| Method | Path | Purpose |
| --- | --- | --- |
| `GET` | `/health` | Returns `status`, `version`, and `ai_provider` |
| `POST` | `/api/ingestions/upload` | Multipart log upload, SHA-256 storage, parsing, persistence |
| `POST` | `/api/ingestions/demo` | Synthetic multi-service log data with a planted spike |
| `GET` | `/api/ingestions` | Paginated ingestion list |
| `GET` | `/api/events` | Paginated events with `service`, `level`, and `since_minutes` filters |
| `POST` | `/api/detect` | Runs statistical detection and alert simulation |
| `GET` | `/api/anomalies` | Paginated anomaly list |
| `GET` | `/api/anomalies/{anomaly_id}` | Single anomaly detail |
| `POST` | `/api/anomalies/{anomaly_id}/summary` | Cached summary generation, with `refresh=true` override |
| `GET` | `/api/alerts` | Paginated simulated alerts |
| `GET` | `/api/summary` | Dashboard totals, error rate, active anomalies, health score |
| `GET` | `/api/metrics/timeseries` | Bucketed total/error counts for charts |

## SQLite And File Storage

- Database file: `backend/data/watchdog.db` locally.
- Uploads: `backend/data/uploads/`.
- Docker mounts `./backend/data` to `/app/data`.
- Tables are auto-created on application startup through SQLAlchemy metadata.
- Log events are persisted in batches for ingestion performance.
- `backend/data/` is ignored by git.

## Log Parsing

The parser is JSON-first and then falls back to regex parsing for common plaintext logs. It normalizes levels to `DEBUG`, `INFO`, `WARN`, `ERROR`, `FATAL`, and `CRITICAL`. Missing timestamps use ingestion time and set `metadata_json={"timestamp_inferred": true}`. Malformed lines are counted without crashing ingestion.

Sample files are available in `backend/sample_logs/`.

## Anomaly Detection And Alerts

Detection groups error counts by service and N-minute buckets, builds a rolling baseline, and creates anomalies when the observed bucket exceeds the configured z-score and minimum error thresholds. Alert rows are always recorded. If `SIMULATED_WEBHOOK_URL` is set, the backend attempts a server-side POST with timeout/error handling; otherwise alerts are marked as simulated.

## Incident Summaries

`POST /api/anomalies/{id}/summary` returns a cached summary when one exists. Use `?refresh=true` to regenerate. Gemini is used when `GEMINI_API_KEY` or `GOOGLE_API_KEY` is configured; failures fall back to the local deterministic provider. Both providers produce:

- What happened
- Likely impact
- Remediation
- Investigation commands

## Tests

Run all backend tests:

```bash
python -m pytest backend/app/tests
```

Coverage focuses on health, parsing, ingestion routes, dashboard metrics, detection, alert behavior, local/Gemini summary providers, and summary endpoint behavior.
