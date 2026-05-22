from __future__ import annotations

from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Anomaly


class AnomalyRepository:
    def __init__(self, db: Session):
        self.db = db

    def create(self, anomaly: Anomaly) -> Anomaly:
        self.db.add(anomaly)
        self.db.commit()
        self.db.refresh(anomaly)
        return anomaly

    def create_many(self, anomalies: list[Anomaly]) -> list[Anomaly]:
        if not anomalies:
            return []

        self.db.add_all(anomalies)
        self.db.commit()
        for anomaly in anomalies:
            self.db.refresh(anomaly)
        return anomalies

    def get(self, anomaly_id: int) -> Anomaly | None:
        return self.db.get(Anomaly, anomaly_id)

    def list(
        self,
        *,
        limit: int = 100,
        offset: int = 0,
        service: str | None = None,
        severity: str | None = None,
    ) -> list[Anomaly]:
        statement = select(Anomaly)
        if service:
            statement = statement.where(Anomaly.service == service)
        if severity:
            statement = statement.where(Anomaly.severity == severity.lower())

        statement = statement.order_by(Anomaly.created_at.desc()).offset(offset).limit(limit)
        return list(self.db.scalars(statement).all())

    def exists_for_bucket(
        self,
        *,
        service: str,
        metric: str,
        bucket_start: datetime,
        bucket_end: datetime,
    ) -> bool:
        statement = (
            select(Anomaly.id)
            .where(Anomaly.service == service)
            .where(Anomaly.metric == metric)
            .where(Anomaly.bucket_start == bucket_start)
            .where(Anomaly.bucket_end == bucket_end)
            .limit(1)
        )
        return self.db.scalar(statement) is not None

    def save_summary(
        self,
        anomaly: Anomaly,
        *,
        provider: str,
        summary_text: str,
        status: str = "generated",
    ) -> Anomaly:
        anomaly.summary_provider = provider
        anomaly.summary_text = summary_text
        anomaly.summary_status = status
        self.db.add(anomaly)
        self.db.commit()
        self.db.refresh(anomaly)
        return anomaly
