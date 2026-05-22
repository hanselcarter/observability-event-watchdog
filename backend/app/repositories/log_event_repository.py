from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import LogEvent


class LogEventRepository:
    def __init__(self, db: Session):
        self.db = db

    def create(self, log_event: LogEvent) -> LogEvent:
        self.db.add(log_event)
        self.db.commit()
        self.db.refresh(log_event)
        return log_event

    def create_many(self, log_events: list[LogEvent]) -> list[LogEvent]:
        if not log_events:
            return []

        self.db.add_all(log_events)
        self.db.commit()
        return log_events

    def get(self, log_event_id: int) -> LogEvent | None:
        return self.db.get(LogEvent, log_event_id)

    def list(
        self,
        *,
        limit: int = 100,
        offset: int = 0,
        service: str | None = None,
        level: str | None = None,
        since_minutes: int | None = None,
    ) -> list[LogEvent]:
        statement = select(LogEvent)

        if service:
            statement = statement.where(LogEvent.service == service)
        if level:
            statement = statement.where(LogEvent.level == level.upper())
        if since_minutes is not None:
            since = datetime.now(timezone.utc) - timedelta(minutes=since_minutes)
            statement = statement.where(LogEvent.timestamp >= since)

        statement = statement.order_by(LogEvent.timestamp.desc()).offset(offset).limit(limit)
        return list(self.db.scalars(statement).all())

    def list_all_ordered(self) -> list[LogEvent]:
        statement = select(LogEvent).order_by(LogEvent.timestamp.asc())
        return list(self.db.scalars(statement).all())

    def list_for_service_between(
        self,
        *,
        service: str,
        start: datetime,
        end: datetime,
        limit: int = 20,
    ) -> list[LogEvent]:
        statement = (
            select(LogEvent)
            .where(LogEvent.service == service)
            .where(LogEvent.timestamp >= start)
            .where(LogEvent.timestamp <= end)
            .order_by(LogEvent.timestamp.asc())
            .limit(limit)
        )
        return list(self.db.scalars(statement).all())
