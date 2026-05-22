import json
from datetime import datetime, timedelta, timezone


def test_upload_ingests_file_and_persists_events(client):
    content = "\n".join(
        [
            '{"timestamp":"2026-05-16T13:00:00Z","level":"INFO","service":"api","message":"ok"}',
            "2026-05-16T13:00:10Z ERROR payments provider timeout",
            "not a parseable log line",
        ]
    )

    response = client.post(
        "/api/ingestions/upload",
        files={"file": ("app.log", content, "text/plain")},
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["source_type"] == "upload"
    assert payload["status"] == "parsed"
    assert payload["total_lines"] == 3
    assert payload["parsed_events"] == 2
    assert payload["parse_errors"] == 1

    events_response = client.get("/api/events")
    assert events_response.status_code == 200
    assert len(events_response.json()["items"]) == 2


def test_demo_endpoint_generates_data_and_resets_by_default(client):
    first = client.post("/api/ingestions/demo")
    second = client.post("/api/ingestions/demo")

    assert first.status_code == 200
    assert second.status_code == 200
    assert second.json()["source_type"] == "demo"
    assert second.json()["parsed_events"] > 0

    ingestions = client.get("/api/ingestions").json()["items"]
    assert len(ingestions) == 1


def test_demo_endpoint_can_append_with_reset_false(client):
    client.post("/api/ingestions/demo")
    response = client.post("/api/ingestions/demo?reset=false")

    assert response.status_code == 200
    ingestions = client.get("/api/ingestions").json()["items"]
    assert len(ingestions) == 2


def test_events_filters_by_service_level_and_since(client):
    now = datetime.now(timezone.utc)
    old_timestamp = (now - timedelta(minutes=15)).isoformat().replace("+00:00", "Z")
    recent_timestamp = (now - timedelta(minutes=1)).isoformat().replace("+00:00", "Z")
    content = "\n".join(
        [
            f'{{"timestamp":"{old_timestamp}","level":"ERROR","service":"payments","message":"old timeout"}}',
            f'{{"timestamp":"{recent_timestamp}","level":"ERROR","service":"payments","message":"recent timeout"}}',
            f'{{"timestamp":"{recent_timestamp}","level":"INFO","service":"api","message":"ok"}}',
        ]
    )
    client.post(
        "/api/ingestions/upload",
        files={"file": ("filter.log", content, "text/plain")},
    )

    response = client.get("/api/events?service=payments&level=ERROR&since_minutes=5")

    assert response.status_code == 200
    items = response.json()["items"]
    assert len(items) == 1
    assert items[0]["service"] == "payments"
    assert items[0]["level"] == "ERROR"
    assert items[0]["message"] == "recent timeout"
    assert json.loads(items[0]["metadata_json"] or "{}") == {}
