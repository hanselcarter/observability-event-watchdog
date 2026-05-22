from datetime import datetime, timedelta, timezone


def _iso(value):
    return value.isoformat().replace("+00:00", "Z")


def test_dashboard_summary_and_timeseries(client):
    now = datetime.now(timezone.utc)
    content = "\n".join(
        [
            f'{{"timestamp":"{_iso(now - timedelta(minutes=10))}","level":"INFO","service":"api","message":"ok"}}',
            f'{{"timestamp":"{_iso(now - timedelta(minutes=5))}","level":"ERROR","service":"api","message":"failed"}}',
            f'{{"timestamp":"{_iso(now - timedelta(minutes=1))}","level":"CRITICAL","service":"payments","message":"down"}}',
        ]
    )
    client.post(
        "/api/ingestions/upload",
        files={"file": ("metrics.log", content, "text/plain")},
    )

    summary = client.get("/api/summary")
    timeseries = client.get("/api/metrics/timeseries?bucket_minutes=5&since_minutes=30")

    assert summary.status_code == 200
    summary_payload = summary.json()
    assert summary_payload["total_events"] == 3
    assert summary_payload["error_rate"] == 66.67
    assert summary_payload["active_anomalies"] == 0
    assert summary_payload["health_score"] < 100
    assert summary_payload["ai_provider"] == "local"

    assert timeseries.status_code == 200
    timeseries_payload = timeseries.json()
    assert timeseries_payload["bucket_minutes"] == 5
    assert timeseries_payload["since_minutes"] == 30
    assert sum(point["total_count"] for point in timeseries_payload["items"]) == 3
    assert sum(point["error_count"] for point in timeseries_payload["items"]) == 2
