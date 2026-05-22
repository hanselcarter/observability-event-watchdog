# Frontend

React + Vite + TypeScript dashboard for the Intelligent Observability & Event Watchdog.

## Setup

From `frontend/`:

```bash
npm install
npm run dev
```

Open `http://localhost:5173`.

Build and test:

```bash
npm run test
npm run build
```

Docker:

```bash
docker compose up --build frontend
```

## Dashboard Workflow

The first screen is the dashboard, not a landing page. The main workflow is:

1. Load health, summary, timeseries, events, anomalies, and alerts.
2. Generate demo data or upload a log file.
3. Run detection when needed.
4. Select an anomaly.
5. Generate or refresh an incident summary.
6. Review recent events and alert records.

The UI includes status cards, loading skeletons, inline error retry, empty states, a traffic/error area chart, anomaly list, alert table, incident summary panel, recent logs, theme toggle, and AI provider badge.

## API Proxy

The frontend calls relative paths:

- `/health`
- `/api/*`

`vite.config.ts` proxies those paths to the backend:

- Local dev outside Docker: `http://localhost:8000`
- Docker Compose: `http://backend:8000`

This avoids browser CORS middleware and keeps Gemini/API secrets server-side.

## UI Stack

- React + Vite + TypeScript
- Tailwind CSS
- Local shadcn-style components in `src/components/ui`
- lucide-react icons
- Recharts for the traffic/error chart
- Inter for UI text and JetBrains Mono for log/code text, loaded in `index.html`

The components follow consistent visual rules: neutral zinc/slate base, one primary blue accent, semantic severity colors, compact 14px dashboard density, skeleton loading states, and responsive grid layout.

## Component Map

| Area | File |
| --- | --- |
| App shell and dashboard composition | `src/App.tsx` |
| API client and response types | `src/lib/api.ts` |
| Formatting helpers | `src/lib/utils.ts` |
| UI primitives | `src/components/ui/*` |
| Global theme tokens | `src/index.css` |
| Smoke tests | `src/App.test.tsx` |

## Tests

```bash
npm run test
```

The smoke tests mock API calls and verify dashboard rendering, loading skeletons, empty state, error state, selected anomaly accessibility, structured incident-summary rendering, copy-to-clipboard success/failure feedback, freshness and qualitative health labels, drag-and-drop upload behavior, and clear Run Detection feedback when no new anomalies are created.
