from datetime import datetime

from pydantic import BaseModel, ConfigDict


class HealthResponse(BaseModel):
    status: str
    version: str
    ai_provider: str


class IngestionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    source_type: str
    filename: str
    stored_path: str
    checksum_sha256: str
    status: str
    total_lines: int
    parsed_events: int
    parse_errors: int
    created_at: datetime
    completed_at: datetime | None = None
    error_message: str | None = None


class IngestionListResponse(BaseModel):
    items: list[IngestionRead]
    limit: int
    offset: int


class LogEventRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    ingestion_id: int
    timestamp: datetime
    service: str
    level: str
    message: str
    raw_line: str
    metadata_json: str | None = None
    created_at: datetime


class LogEventListResponse(BaseModel):
    items: list[LogEventRead]
    limit: int
    offset: int


class AnomalyRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    service: str
    bucket_start: datetime
    bucket_end: datetime
    metric: str
    observed_value: float
    baseline_value: float
    z_score: float
    severity: str
    summary_status: str
    summary_provider: str | None = None
    summary_text: str | None = None
    created_at: datetime


class AnomalyListResponse(BaseModel):
    items: list[AnomalyRead]
    limit: int
    offset: int


class AlertRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    anomaly_id: int | None = None
    status: str
    target_url: str | None = None
    payload_json: str
    response_status: int | None = None
    response_body: str | None = None
    created_at: datetime
    sent_at: datetime | None = None


class AlertListResponse(BaseModel):
    items: list[AlertRead]
    limit: int
    offset: int


class DetectionRunResponse(BaseModel):
    scanned_events: int
    created_anomalies: int
    created_alerts: int
    anomalies: list[AnomalyRead]


class DashboardSummaryResponse(BaseModel):
    total_events: int
    error_rate: float
    active_anomalies: int
    health_score: int
    ai_provider: str


class TimeseriesPoint(BaseModel):
    bucket_start: datetime
    total_count: int
    error_count: int


class TimeseriesResponse(BaseModel):
    bucket_minutes: int
    since_minutes: int
    items: list[TimeseriesPoint]


class IncidentSummaryResponse(BaseModel):
    anomaly_id: int
    summary_status: str
    summary_provider: str
    summary_text: str
    cached: bool
