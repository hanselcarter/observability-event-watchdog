from datetime import datetime, timezone

from app.config import Settings
from app.models import Anomaly
from app.services.incident_summary import (
    IncidentSummaryService,
    LocalSummaryProvider,
    ensure_required_sections,
    normalize_summary_text,
)


def _create_anomaly(db_session) -> Anomaly:
    anomaly = Anomaly(
        service="payments",
        bucket_start=datetime(2026, 5, 17, 9, 0, tzinfo=timezone.utc),
        bucket_end=datetime(2026, 5, 17, 9, 5, tzinfo=timezone.utc),
        metric="error_count",
        observed_value=13,
        baseline_value=0,
        z_score=13,
        severity="critical",
    )
    db_session.add(anomaly)
    db_session.commit()
    db_session.refresh(anomaly)
    return anomaly


def _assert_four_sections(text: str) -> None:
    assert "## What happened" in text
    assert "## Likely impact" in text
    assert "## Remediation" in text
    assert "## Investigation commands" in text


def test_local_summary_provider_has_required_sections(db_session):
    anomaly = _create_anomaly(db_session)

    summary = LocalSummaryProvider().generate(anomaly, [])

    _assert_four_sections(summary)
    assert "payments" in summary
    assert "critical" in summary


def test_unstructured_summary_text_is_salvaged_with_required_sections():
    summary = ensure_required_sections("Gemini returned a plain incident paragraph.")

    _assert_four_sections(summary)
    assert "Gemini returned a plain incident paragraph." in summary


def test_summary_normalization_replaces_external_investigation_commands(db_session):
    anomaly = _create_anomaly(db_session)
    raw_summary = "\n\n".join(
        [
            "## What happened\nPayments failed.",
            "## Likely impact\nCheckout failures.",
            "## Remediation\nInspect local logs.",
            "## Investigation commands\n"
            "- curl http://localhost:9090/api/v1/query\n"
            "- curl http://localhost:3000/api/v1/logql/query\n"
            "- curl http://payment-gateway.example.com/status",
        ]
    )

    summary = normalize_summary_text(raw_summary, anomaly)

    _assert_four_sections(summary)
    assert "localhost:9090" not in summary
    assert "localhost:3000" not in summary
    assert "payment-gateway.example.com" not in summary
    assert f"curl http://localhost:8000/api/anomalies/{anomaly.id}" in summary
    assert f'curl "http://localhost:8000/api/events?service={anomaly.service}&level=ERROR"' in summary
    assert "docker compose logs backend" in summary


def test_summary_endpoint_generates_and_caches_local_summary(client, db_session):
    anomaly = _create_anomaly(db_session)

    first = client.post(f"/api/anomalies/{anomaly.id}/summary")
    second = client.post(f"/api/anomalies/{anomaly.id}/summary")

    assert first.status_code == 200
    assert second.status_code == 200
    assert first.json()["summary_provider"] == "local"
    assert first.json()["cached"] is False
    assert second.json()["cached"] is True
    _assert_four_sections(first.json()["summary_text"])


def test_summary_endpoint_refresh_regenerates_summary(client, db_session):
    anomaly = _create_anomaly(db_session)

    client.post(f"/api/anomalies/{anomaly.id}/summary")
    refreshed = client.post(f"/api/anomalies/{anomaly.id}/summary?refresh=true")

    assert refreshed.status_code == 200
    assert refreshed.json()["cached"] is False
    assert refreshed.json()["summary_provider"] == "local"


def test_summary_endpoint_returns_404_for_missing_anomaly(client):
    response = client.post("/api/anomalies/999/summary")

    assert response.status_code == 404


class FakeGeminiResponse:
    text = "\n\n".join(
        [
            "## What happened\nGemini saw a payments spike.",
            "## Likely impact\nCheckout failures may increase.",
            "## Remediation\nCheck the provider and retry queue.",
            "## Investigation commands\n- curl http://localhost:8000/api/anomalies/1",
        ]
    )


class FakeGeminiModels:
    def __init__(self):
        self.calls = []

    def generate_content(self, model, contents):
        self.calls.append((model, contents))
        return FakeGeminiResponse()


class FakeGeminiClient:
    def __init__(self):
        self.models = FakeGeminiModels()


def test_gemini_summary_provider_can_be_mocked(db_session):
    anomaly = _create_anomaly(db_session)
    client = FakeGeminiClient()
    settings = Settings(gemini_api_key="test-key", gemini_model="gemini-test")

    result = IncidentSummaryService(
        db_session,
        settings=settings,
        gemini_client=client,
    ).generate_for(anomaly, refresh=True)

    assert result.provider == "gemini"
    assert result.cached is False
    assert client.models.calls[0][0] == "gemini-test"
    _assert_four_sections(result.text)
    assert "docker compose logs backend" in result.text


class UnstructuredGeminiResponse:
    text = "Payments is failing intermittently. Check provider latency and retry queue."


class UnstructuredGeminiModels:
    def generate_content(self, model, contents):
        return UnstructuredGeminiResponse()


class UnstructuredGeminiClient:
    models = UnstructuredGeminiModels()


def test_gemini_unstructured_response_is_salvaged(db_session):
    anomaly = _create_anomaly(db_session)
    settings = Settings(gemini_api_key="test-key")

    result = IncidentSummaryService(
        db_session,
        settings=settings,
        gemini_client=UnstructuredGeminiClient(),
    ).generate_for(anomaly, refresh=True)

    assert result.provider == "gemini"
    _assert_four_sections(result.text)
    assert "Payments is failing intermittently" in result.text
    assert "docker compose logs backend" in result.text


class FailingGeminiModels:
    def generate_content(self, model, contents):
        raise RuntimeError("provider unavailable")


class FailingGeminiClient:
    models = FailingGeminiModels()


def test_gemini_failure_falls_back_to_local_summary(db_session):
    anomaly = _create_anomaly(db_session)
    settings = Settings(gemini_api_key="test-key")

    result = IncidentSummaryService(
        db_session,
        settings=settings,
        gemini_client=FailingGeminiClient(),
    ).generate_for(anomaly, refresh=True)

    assert result.provider == "local"
    _assert_four_sections(result.text)
