const API_BASE = import.meta.env.VITE_API_URL ?? '/api'

export type HealthResponse = {
  status: string
  version: string
  ai_provider: 'gemini' | 'local'
}

export type DashboardSummary = {
  total_events: number
  error_rate: number
  active_anomalies: number
  health_score: number
  ai_provider: 'gemini' | 'local'
}

export type TimeseriesPoint = {
  bucket_start: string
  total_count: number
  error_count: number
}

export type TimeseriesResponse = {
  bucket_minutes: number
  since_minutes: number
  items: TimeseriesPoint[]
}

export type Ingestion = {
  id: number
  source_type: string
  filename: string
  stored_path: string
  checksum_sha256: string
  status: string
  total_lines: number
  parsed_events: number
  parse_errors: number
  created_at: string
  completed_at: string | null
  error_message: string | null
}

export type LogEvent = {
  id: number
  ingestion_id: number
  timestamp: string
  service: string
  level: string
  message: string
  raw_line: string
  metadata_json: string | null
  created_at: string
}

export type Anomaly = {
  id: number
  service: string
  bucket_start: string
  bucket_end: string
  metric: string
  observed_value: number
  baseline_value: number
  z_score: number
  severity: 'low' | 'medium' | 'high' | 'critical'
  summary_status: string
  summary_provider: string | null
  summary_text: string | null
  created_at: string
}

export type Alert = {
  id: number
  anomaly_id: number | null
  status: string
  target_url: string | null
  payload_json: string
  response_status: number | null
  response_body: string | null
  created_at: string
  sent_at: string | null
}

export type DetectionRun = {
  scanned_events: number
  created_anomalies: number
  created_alerts: number
  anomalies: Anomaly[]
}

export type IncidentSummary = {
  anomaly_id: number
  summary_status: string
  summary_provider: string
  summary_text: string
  cached: boolean
}

type ListResponse<T> = {
  items: T[]
  limit: number
  offset: number
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(path, init)
  if (!response.ok) {
    throw new Error(`${response.status} ${response.statusText}`)
  }
  return response.json() as Promise<T>
}

export const api = {
  health: () => request<HealthResponse>('/health'),
  summary: () => request<DashboardSummary>(`${API_BASE}/summary`),
  timeseries: () =>
    request<TimeseriesResponse>(
      `${API_BASE}/metrics/timeseries?bucket_minutes=5&since_minutes=360`,
    ),
  ingestions: () => request<ListResponse<Ingestion>>(`${API_BASE}/ingestions`),
  events: () => request<ListResponse<LogEvent>>(`${API_BASE}/events?limit=200`),
  anomalies: () => request<ListResponse<Anomaly>>(`${API_BASE}/anomalies`),
  alerts: () => request<ListResponse<Alert>>(`${API_BASE}/alerts`),
  generateDemo: () =>
    request<Ingestion>(`${API_BASE}/ingestions/demo`, { method: 'POST' }),
  runDetection: () =>
    request<DetectionRun>(`${API_BASE}/detect`, { method: 'POST' }),
  uploadLogs: (file: File) => {
    const formData = new FormData()
    formData.append('file', file)
    return request<Ingestion>(`${API_BASE}/ingestions/upload`, {
      method: 'POST',
      body: formData,
    })
  },
  summarize: (anomalyId: number, refresh = false) =>
    request<IncidentSummary>(
      `${API_BASE}/anomalies/${anomalyId}/summary?refresh=${refresh}`,
      { method: 'POST' },
    ),
}
