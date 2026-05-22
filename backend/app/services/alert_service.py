import json
from datetime import datetime, timezone
from typing import Any

import httpx
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.models import Alert, Anomaly
from app.repositories.alert_repository import AlertRepository


class AlertService:
    def __init__(
        self,
        db: Session,
        settings: Settings | None = None,
        http_client: httpx.Client | None = None,
    ):
        self.db = db
        self.settings = settings or get_settings()
        self.repository = AlertRepository(db)
        self.http_client = http_client

    def create_for_anomaly(self, anomaly: Anomaly) -> Alert:
        payload = self._payload_for(anomaly)
        target_url = self.settings.simulated_webhook_url
        alert = self.repository.create(
            Alert(
                anomaly_id=anomaly.id,
                status="queued",
                target_url=target_url,
                payload_json=json.dumps(payload, sort_keys=True),
            )
        )

        if not target_url:
            alert.status = "simulated"
            alert.sent_at = datetime.now(timezone.utc)
            alert.response_body = "SIMULATED_WEBHOOK_URL not configured"
            return self.repository.save(alert)

        return self._post_alert(alert, payload)

    def _post_alert(self, alert: Alert, payload: dict[str, Any]) -> Alert:
        client = self.http_client or httpx.Client(timeout=3.0)
        should_close = self.http_client is None

        try:
            response = client.post(alert.target_url or "", json=payload)
            alert.response_status = response.status_code
            alert.response_body = response.text[:1000]
            alert.sent_at = datetime.now(timezone.utc)
            alert.status = "sent" if 200 <= response.status_code < 300 else "failed"
        except httpx.HTTPError as exc:
            alert.status = "failed"
            alert.sent_at = datetime.now(timezone.utc)
            alert.response_body = str(exc)
        finally:
            if should_close:
                client.close()

        return self.repository.save(alert)

    def _payload_for(self, anomaly: Anomaly) -> dict[str, Any]:
        return {
            "event_type": "watchdog.anomaly.detected",
            "anomaly_id": anomaly.id,
            "service": anomaly.service,
            "severity": anomaly.severity,
            "metric": anomaly.metric,
            "observed_value": anomaly.observed_value,
            "baseline_value": anomaly.baseline_value,
            "z_score": anomaly.z_score,
            "bucket_start": anomaly.bucket_start.isoformat(),
            "bucket_end": anomaly.bucket_end.isoformat(),
            "created_at": anomaly.created_at.isoformat(),
        }
