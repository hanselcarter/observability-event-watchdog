import json
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any


SUPPORTED_LEVELS = {"DEBUG", "INFO", "WARN", "ERROR", "FATAL", "CRITICAL"}
LEVEL_ALIASES = {"WARNING": "WARN"}

TIMESTAMP_KEYS = ("timestamp", "time", "ts")
LEVEL_KEYS = ("level", "severity")
SERVICE_KEYS = ("service", "app", "logger")
MESSAGE_KEYS = ("message", "msg")

ISO_TIMESTAMP = r"\d{4}-\d{2}-\d{2}[T ][0-9:.+-]+Z?"
LEVEL_PATTERN = r"\[?(DEBUG|INFO|WARN|WARNING|ERROR|FATAL|CRITICAL)\]?"

TEXT_PATTERNS = [
    re.compile(
        rf"^\s*(?P<timestamp>{ISO_TIMESTAMP})\s+"
        rf"(?P<level>{LEVEL_PATTERN})\s+"
        r"(?P<service>[A-Za-z0-9_.-]+)\s*[-:]?\s*"
        r"(?P<message>.*)\s*$",
        re.IGNORECASE,
    ),
    re.compile(
        rf"^\s*(?P<timestamp>{ISO_TIMESTAMP})\s+"
        rf"\[(?P<level>DEBUG|INFO|WARN|WARNING|ERROR|FATAL|CRITICAL)\]\s+"
        r"(?P<service>[A-Za-z0-9_.-]+)\s*[-:]?\s*"
        r"(?P<message>.*)\s*$",
        re.IGNORECASE,
    ),
    re.compile(
        rf"^\s*(?P<level>{LEVEL_PATTERN})\s+"
        r"(?P<service>[A-Za-z0-9_.-]+)\s*[-:]?\s*"
        r"(?P<message>.*)\s*$",
        re.IGNORECASE,
    ),
]


@dataclass(frozen=True)
class ParsedLogEvent:
    timestamp: datetime
    service: str
    level: str
    message: str
    raw_line: str
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class ParseResult:
    events: list[ParsedLogEvent]
    errors: list[str]
    total_lines: int


def normalize_level(value: Any) -> str | None:
    if value is None:
        return None

    normalized = str(value).strip().strip("[]").upper()
    normalized = LEVEL_ALIASES.get(normalized, normalized)
    if normalized not in SUPPORTED_LEVELS:
        return None
    return normalized


def normalize_timestamp(value: Any, fallback: datetime) -> tuple[datetime, bool]:
    if value in (None, ""):
        return ensure_utc(fallback), True

    if isinstance(value, (int, float)):
        return datetime.fromtimestamp(float(value), tz=timezone.utc), False

    if isinstance(value, datetime):
        return ensure_utc(value), False

    text = str(value).strip().replace(",", ".")
    if text.endswith("Z"):
        text = f"{text[:-1]}+00:00"

    try:
        return ensure_utc(datetime.fromisoformat(text)), False
    except ValueError:
        return ensure_utc(fallback), True


def ensure_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def parse_line(raw_line: str, *, ingestion_time: datetime | None = None) -> ParsedLogEvent | None:
    ingestion_time = ensure_utc(ingestion_time or datetime.now(timezone.utc))
    line = raw_line.strip()
    if not line:
        return None

    parsed_json = _parse_json_line(line, raw_line=raw_line, ingestion_time=ingestion_time)
    if parsed_json is not None:
        return parsed_json

    return _parse_text_line(line, raw_line=raw_line, ingestion_time=ingestion_time)


def parse_lines(lines: list[str], *, ingestion_time: datetime | None = None) -> ParseResult:
    ingestion_time = ensure_utc(ingestion_time or datetime.now(timezone.utc))
    events: list[ParsedLogEvent] = []
    errors: list[str] = []

    for line_number, line in enumerate(lines, start=1):
        if not line.strip():
            continue

        parsed = parse_line(line, ingestion_time=ingestion_time)
        if parsed is None:
            errors.append(f"line {line_number}: unable to parse")
            continue
        events.append(parsed)

    return ParseResult(events=events, errors=errors, total_lines=len(lines))


def _parse_json_line(
    line: str,
    *,
    raw_line: str,
    ingestion_time: datetime,
) -> ParsedLogEvent | None:
    try:
        payload = json.loads(line)
    except json.JSONDecodeError:
        return None

    if not isinstance(payload, dict):
        return None

    level = normalize_level(_first_value(payload, LEVEL_KEYS))
    message = _first_value(payload, MESSAGE_KEYS)
    if level is None or message is None:
        return None

    service = _first_value(payload, SERVICE_KEYS) or "unknown"
    timestamp, inferred = normalize_timestamp(_first_value(payload, TIMESTAMP_KEYS), ingestion_time)

    known_keys = set(TIMESTAMP_KEYS + LEVEL_KEYS + SERVICE_KEYS + MESSAGE_KEYS)
    metadata = {key: value for key, value in payload.items() if key not in known_keys}
    if inferred:
        metadata["timestamp_inferred"] = True

    return ParsedLogEvent(
        timestamp=timestamp,
        service=str(service),
        level=level,
        message=str(message),
        raw_line=raw_line.rstrip("\n"),
        metadata=metadata,
    )


def _parse_text_line(
    line: str,
    *,
    raw_line: str,
    ingestion_time: datetime,
) -> ParsedLogEvent | None:
    for pattern in TEXT_PATTERNS:
        match = pattern.match(line)
        if not match:
            continue

        groups = match.groupdict()
        level = normalize_level(groups.get("level"))
        message = (groups.get("message") or "").strip()
        if level is None or not message:
            return None

        timestamp, inferred = normalize_timestamp(groups.get("timestamp"), ingestion_time)
        metadata = {"timestamp_inferred": True} if inferred else {}

        return ParsedLogEvent(
            timestamp=timestamp,
            service=(groups.get("service") or "unknown").strip(),
            level=level,
            message=message,
            raw_line=raw_line.rstrip("\n"),
            metadata=metadata,
        )

    return None


def _first_value(payload: dict[str, Any], keys: tuple[str, ...]) -> Any:
    for key in keys:
        if key in payload:
            return payload[key]
    return None
