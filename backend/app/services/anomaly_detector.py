from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from math import sqrt

from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.models import Anomaly, LogEvent
from app.repositories.anomaly_repository import AnomalyRepository
from app.repositories.log_event_repository import LogEventRepository
from app.services.alert_service import AlertService


ERROR_LEVELS = {"ERROR", "FATAL", "CRITICAL"}
METRIC_NAME = "error_count"


@dataclass(frozen=True)
class DetectionResult:
    scanned_events: int
    anomalies: list[Anomaly]
    created_alerts: int


class AnomalyDetector:
    def __init__(self, db: Session, settings: Settings | None = None):
        self.db = db
        self.settings = settings or get_settings()
        self.log_events = LogEventRepository(db)
        self.anomalies = AnomalyRepository(db)
        self.alerts = AlertService(db, settings=self.settings)

    def run(self) -> DetectionResult:
        events = self.log_events.list_all_ordered()
        candidates = self._detect(events)
        created_anomalies: list[Anomaly] = []

        for candidate in candidates:
            if self.anomalies.exists_for_bucket(
                service=candidate.service,
                metric=candidate.metric,
                bucket_start=candidate.bucket_start,
                bucket_end=candidate.bucket_end,
            ):
                continue
            created_anomalies.append(self.anomalies.create(candidate))

        created_alerts = 0
        for anomaly in created_anomalies:
            self.alerts.create_for_anomaly(anomaly)
            created_alerts += 1

        return DetectionResult(
            scanned_events=len(events),
            anomalies=created_anomalies,
            created_alerts=created_alerts,
        )

    def _detect(self, events: list[LogEvent]) -> list[Anomaly]:
        bucket_minutes = self.settings.anomaly_bucket_minutes
        lookback = self.settings.anomaly_lookback_buckets
        threshold = self.settings.anomaly_z_threshold
        min_errors = self.settings.anomaly_min_errors

        service_buckets: dict[str, dict[datetime, dict[str, object]]] = defaultdict(
            lambda: defaultdict(lambda: {"total": 0, "errors": 0, "levels": set()})
        )

        for event in events:
            timestamp = _ensure_utc(event.timestamp)
            bucket_start = _bucket_start(timestamp, bucket_minutes)
            bucket = service_buckets[event.service][bucket_start]
            bucket["total"] = int(bucket["total"]) + 1
            if event.level in ERROR_LEVELS:
                bucket["errors"] = int(bucket["errors"]) + 1
                levels = bucket["levels"]
                if isinstance(levels, set):
                    levels.add(event.level)

        candidates: list[Anomaly] = []
        for service, buckets in service_buckets.items():
            ordered_starts = sorted(buckets)
            for index, bucket_start in enumerate(ordered_starts):
                if index < lookback:
                    continue

                current = buckets[bucket_start]
                observed = int(current["errors"])
                if observed < min_errors:
                    continue

                history = [
                    int(buckets[start]["errors"])
                    for start in ordered_starts[max(0, index - lookback) : index]
                ]
                baseline = sum(history) / len(history) if history else 0.0
                z_score = _z_score(observed, baseline, history)
                if z_score < threshold:
                    continue

                levels = current["levels"]
                error_levels = levels if isinstance(levels, set) else set()
                candidates.append(
                    Anomaly(
                        service=service,
                        bucket_start=bucket_start,
                        bucket_end=bucket_start + timedelta(minutes=bucket_minutes),
                        metric=METRIC_NAME,
                        observed_value=float(observed),
                        baseline_value=round(float(baseline), 3),
                        z_score=round(float(z_score), 3),
                        severity=_severity(z_score, observed, error_levels),
                        summary_status="none",
                    )
                )

        return candidates


def _ensure_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def _bucket_start(value: datetime, bucket_minutes: int) -> datetime:
    value = _ensure_utc(value)
    minute = (value.minute // bucket_minutes) * bucket_minutes
    return value.replace(minute=minute, second=0, microsecond=0)


def _z_score(observed: int, baseline: float, history: list[int]) -> float:
    if not history:
        return float(observed)

    variance = sum((value - baseline) ** 2 for value in history) / len(history)
    stddev = sqrt(variance)
    if stddev == 0:
        return float(observed - baseline) if observed > baseline else 0.0
    return (observed - baseline) / stddev


def _severity(z_score: float, observed: int, levels: set[str]) -> str:
    if "CRITICAL" in levels or "FATAL" in levels or z_score >= 5.0 or observed >= 20:
        return "critical"
    if z_score >= 3.5 or observed >= 12:
        return "high"
    if z_score >= 2.5 or observed >= 5:
        return "medium"
    return "low"
