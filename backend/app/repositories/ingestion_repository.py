from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Ingestion


class IngestionRepository:
    def __init__(self, db: Session):
        self.db = db

    def create(self, ingestion: Ingestion) -> Ingestion:
        self.db.add(ingestion)
        self.db.commit()
        self.db.refresh(ingestion)
        return ingestion

    def get(self, ingestion_id: int) -> Ingestion | None:
        return self.db.get(Ingestion, ingestion_id)

    def list(self, limit: int = 100, offset: int = 0) -> list[Ingestion]:
        statement = (
            select(Ingestion)
            .order_by(Ingestion.created_at.desc())
            .offset(offset)
            .limit(limit)
        )
        return list(self.db.scalars(statement).all())

    def mark_parsed(
        self,
        ingestion: Ingestion,
        *,
        total_lines: int,
        parsed_events: int,
        parse_errors: int,
    ) -> Ingestion:
        ingestion.status = "parsed"
        ingestion.total_lines = total_lines
        ingestion.parsed_events = parsed_events
        ingestion.parse_errors = parse_errors
        ingestion.completed_at = datetime.now(timezone.utc)
        ingestion.error_message = None
        self.db.add(ingestion)
        self.db.commit()
        self.db.refresh(ingestion)
        return ingestion

    def mark_failed(self, ingestion: Ingestion, error_message: str) -> Ingestion:
        ingestion.status = "failed"
        ingestion.completed_at = datetime.now(timezone.utc)
        ingestion.error_message = error_message
        self.db.add(ingestion)
        self.db.commit()
        self.db.refresh(ingestion)
        return ingestion
