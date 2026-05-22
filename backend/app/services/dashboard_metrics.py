from collections import defaultdict
from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.models import LogEvent
from app.repositories.anomaly_repository import AnomalyRepository
from app.repositories.log_event_repository import LogEventRepository


ERROR_LEVELS = {"ERROR", "FATAL", "CRITICAL"}


class DashboardMetricsService:
    def __init__(self, db: Session, settings: Settings | None = None):
        self.db = db
        self.settings = settings or get_settings()
        self.log_events = LogEventRepository(db)
        self.anomalies = AnomalyRepository(db)

    def summary(self) -> dict[str, int | float | str]:
        events = self.log_events.list_all_ordered()
        total_events = len(events)
        error_events = sum(1 for event in events if event.level in ERROR_LEVELS)
        error_rate = round((error_events / total_events) * 100, 2) if total_events else 0.0
        active_anomalies = len(self.anomalies.list(limit=500))
        health_score = self._health_score(error_rate, active_anomalies)

        return {
            "total_events": total_events,
            "error_rate": error_rate,
            "active_anomalies": active_anomalies,
            "health_score": health_score,
            "ai_provider": self.settings.configured_summary_provider,
        }

    def timeseries(self, *, bucket_minutes: int = 5, since_minutes: int = 360) -> dict:
        now = datetime.now(timezone.utc)
        since = now - timedelta(minutes=since_minutes)
        events = [
            event
            for event in self.log_events.list_all_ordered()
            if _ensure_utc(event.timestamp) >= since
        ]
        buckets: dict[datetime, dict[str, int]] = defaultdict(
            lambda: {"total_count": 0, "error_count": 0}
        )

        for event in events:
            bucket_start = _bucket_start(_ensure_utc(event.timestamp), bucket_minutes)
            buckets[bucket_start]["total_count"] += 1
            if event.level in ERROR_LEVELS:
                buckets[bucket_start]["error_count"] += 1

        items = [
            {
                "bucket_start": bucket_start,
                "total_count": values["total_count"],
                "error_count": values["error_count"],
            }
            for bucket_start, values in sorted(buckets.items())
        ]

        return {
            "bucket_minutes": bucket_minutes,
            "since_minutes": since_minutes,
            "items": items,
        }

    def _health_score(self, error_rate: float, active_anomalies: int) -> int:
        score = 100 - min(60, int(error_rate * 4)) - min(30, active_anomalies * 10)
        return max(0, min(100, score))


def _ensure_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def _bucket_start(value: datetime, bucket_minutes: int) -> datetime:
    minute = (value.minute // bucket_minutes) * bucket_minutes
    return value.replace(minute=minute, second=0, microsecond=0)
