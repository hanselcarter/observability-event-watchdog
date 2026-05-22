from datetime import datetime, timedelta, timezone

from app.config import Settings
from app.models import Anomaly
from app.services.alert_service import AlertService


def _iso(value: datetime) -> str:
    return value.isoformat().replace("+00:00", "Z")


def _spike_log(service: str = "payments", errors: int = 13, level: str = "ERROR") -> str:
    spike_start = datetime(2026, 5, 17, 9, 5, tzinfo=timezone.utc)
    start = spike_start - timedelta(minutes=65)
    lines: list[str] = []

    for bucket in range(13):
        timestamp = start + timedelta(minutes=5 * bucket)
        lines.append(
            f'{{"timestamp":"{_iso(timestamp)}","level":"INFO",'
            f'"service":"{service}","message":"healthy bucket {bucket}"}}'
        )

    for index in range(errors):
        timestamp = spike_start + timedelta(seconds=index * 10)
        lines.append(
            f'{{"timestamp":"{_iso(timestamp)}","level":"{level}",'
            f'"service":"{service}","message":"provider timeout {index}"}}'
        )

    return "\n".join(lines)


def _stable_log(service: str = "api-gateway") -> str:
    start = datetime(2026, 5, 17, 8, 0, tzinfo=timezone.utc)
    lines: list[str] = []

    for bucket in range(13):
        timestamp = start + timedelta(minutes=5 * bucket)
        lines.append(
            f'{{"timestamp":"{_iso(timestamp)}","level":"INFO",'
            f'"service":"{service}","message":"healthy bucket {bucket}"}}'
        )

    return "\n".join(lines)


def test_detect_creates_anomaly_and_simulated_alert(client):
    client.post(
        "/api/ingestions/upload",
        files={"file": ("spike.log", _spike_log(), "text/plain")},
    )

    response = client.post("/api/detect")

    assert response.status_code == 200
    payload = response.json()
    assert payload["scanned_events"] > 0
    assert payload["created_anomalies"] == 1
    assert payload["created_alerts"] == 1
    assert payload["anomalies"][0]["service"] == "payments"
    assert payload["anomalies"][0]["severity"] == "critical"

    alerts = client.get("/api/alerts").json()["items"]
    assert len(alerts) == 1
    assert alerts[0]["status"] == "simulated"


def test_detect_does_not_create_false_positive_for_stable_traffic(client):
    client.post(
        "/api/ingestions/upload",
        files={"file": ("stable.log", _stable_log(), "text/plain")},
    )

    response = client.post("/api/detect")

    assert response.status_code == 200
    assert response.json()["created_anomalies"] == 0
    assert client.get("/api/alerts").json()["items"] == []


def test_detect_prevents_duplicate_anomalies(client):
    client.post(
        "/api/ingestions/upload",
        files={"file": ("spike.log", _spike_log(), "text/plain")},
    )

    first = client.post("/api/detect")
    second = client.post("/api/detect")

    assert first.json()["created_anomalies"] == 1
    assert second.json()["created_anomalies"] == 0
    assert len(client.get("/api/anomalies").json()["items"]) == 1
    assert len(client.get("/api/alerts").json()["items"]) == 1


def test_anomaly_detail_endpoint(client):
    client.post(
        "/api/ingestions/upload",
        files={"file": ("spike.log", _spike_log(), "text/plain")},
    )
    detect_response = client.post("/api/detect").json()
    anomaly_id = detect_response["anomalies"][0]["id"]

    response = client.get(f"/api/anomalies/{anomaly_id}")

    assert response.status_code == 200
    assert response.json()["id"] == anomaly_id


def test_critical_severity_when_critical_events_are_present(client):
    client.post(
        "/api/ingestions/upload",
        files={"file": ("critical.log", _spike_log(errors=6, level="CRITICAL"), "text/plain")},
    )

    response = client.post("/api/detect")

    assert response.status_code == 200
    assert response.json()["anomalies"][0]["severity"] == "critical"


class FakeResponse:
    status_code = 202
    text = "accepted"


class FakeHttpClient:
    def __init__(self):
        self.calls: list[tuple[str, dict]] = []

    def post(self, url, json):
        self.calls.append((url, json))
        return FakeResponse()


def test_alert_service_posts_when_url_is_configured(db_session):
    anomaly = Anomaly(
        service="payments",
        bucket_start=datetime(2026, 5, 17, 9, 0, tzinfo=timezone.utc),
        bucket_end=datetime(2026, 5, 17, 9, 5, tzinfo=timezone.utc),
        metric="error_count",
        observed_value=13,
        baseline_value=0,
        z_score=13,
        severity="high",
    )
    db_session.add(anomaly)
    db_session.commit()
    db_session.refresh(anomaly)
    client = FakeHttpClient()
    settings = Settings(simulated_webhook_url="https://example.invalid/webhook")

    alert = AlertService(db_session, settings=settings, http_client=client).create_for_anomaly(
        anomaly
    )

    assert alert.status == "sent"
    assert alert.response_status == 202
    assert len(client.calls) == 1
    assert client.calls[0][0] == "https://example.invalid/webhook"
    assert client.calls[0][1]["event_type"] == "watchdog.anomaly.detected"
