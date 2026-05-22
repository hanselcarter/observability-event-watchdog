from datetime import datetime, timezone

from app.services.log_parser import parse_line, parse_lines


INGESTION_TIME = datetime(2026, 5, 16, 13, 0, tzinfo=timezone.utc)


def test_parse_json_line():
    parsed = parse_line(
        '{"timestamp":"2026-05-16T13:01:00Z","level":"ERROR",'
        '"service":"payments","message":"provider timeout","request_id":"abc"}',
        ingestion_time=INGESTION_TIME,
    )

    assert parsed is not None
    assert parsed.timestamp == datetime(2026, 5, 16, 13, 1, tzinfo=timezone.utc)
    assert parsed.level == "ERROR"
    assert parsed.service == "payments"
    assert parsed.message == "provider timeout"
    assert parsed.metadata == {"request_id": "abc"}


def test_parse_regex_line():
    parsed = parse_line(
        "2026-05-16 13:02:00 [ERROR] api-gateway - request failed",
        ingestion_time=INGESTION_TIME,
    )

    assert parsed is not None
    assert parsed.timestamp == datetime(2026, 5, 16, 13, 2, tzinfo=timezone.utc)
    assert parsed.level == "ERROR"
    assert parsed.service == "api-gateway"
    assert parsed.message == "request failed"


def test_malformed_line_counts_as_error():
    result = parse_lines(["this is not a supported log line"], ingestion_time=INGESTION_TIME)

    assert result.events == []
    assert len(result.errors) == 1
    assert result.total_lines == 1


def test_missing_timestamp_uses_ingestion_time_and_metadata_flag():
    parsed = parse_line("WARN worker retry queue depth high", ingestion_time=INGESTION_TIME)

    assert parsed is not None
    assert parsed.timestamp == INGESTION_TIME
    assert parsed.metadata == {"timestamp_inferred": True}


def test_level_normalization_warning_to_warn():
    parsed = parse_line(
        '{"timestamp":"2026-05-16T13:01:00Z","severity":"WARNING",'
        '"app":"worker","msg":"queue depth high"}',
        ingestion_time=INGESTION_TIME,
    )

    assert parsed is not None
    assert parsed.level == "WARN"
    assert parsed.service == "worker"
