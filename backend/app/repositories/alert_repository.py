from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Alert


class AlertRepository:
    def __init__(self, db: Session):
        self.db = db

    def create(self, alert: Alert) -> Alert:
        self.db.add(alert)
        self.db.commit()
        self.db.refresh(alert)
        return alert

    def save(self, alert: Alert) -> Alert:
        self.db.add(alert)
        self.db.commit()
        self.db.refresh(alert)
        return alert

    def get(self, alert_id: int) -> Alert | None:
        return self.db.get(Alert, alert_id)

    def list(
        self,
        *,
        limit: int = 100,
        offset: int = 0,
        status: str | None = None,
    ) -> list[Alert]:
        statement = select(Alert)
        if status:
            statement = statement.where(Alert.status == status.lower())

        statement = statement.order_by(Alert.created_at.desc()).offset(offset).limit(limit)
        return list(self.db.scalars(statement).all())
