import json
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from pathlib import Path
from re import sub

from sqlalchemy import delete
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.models import Alert, Anomaly, Ingestion, LogEvent
from app.repositories.ingestion_repository import IngestionRepository
from app.repositories.log_event_repository import LogEventRepository
from app.services.log_parser import ParsedLogEvent, parse_lines


class IngestionService:
    def __init__(self, db: Session, settings: Settings | None = None):
        self.db = db
        self.settings = settings or get_settings()
        self.ingestions = IngestionRepository(db)
        self.log_events = LogEventRepository(db)

    def ingest_upload(self, *, filename: str, content: bytes) -> Ingestion:
        return self._ingest_content(
            source_type="upload",
            filename=filename,
            content=content,
        )

    def generate_demo(self, *, reset: bool = True) -> Ingestion:
        if reset:
            self.reset_runtime_data()

        now = datetime.now(timezone.utc).replace(second=0, microsecond=0)
        start = now - timedelta(hours=6)
        lines: list[str] = []
        services = ["api-gateway", "payments", "worker"]

        for bucket in range(72):
            timestamp = start + timedelta(minutes=5 * bucket)
            for service in services:
                lines.append(
                    json.dumps(
                        {
                            "timestamp": timestamp.isoformat().replace("+00:00", "Z"),
                            "level": "INFO",
                            "service": service,
                            "message": f"{service} handled request batch {bucket}",
                            "request_count": 120 + bucket,
                        }
                    )
                )

                if bucket % 18 == 0 and service == "worker":
                    lines.append(
                        json.dumps(
                            {
                                "timestamp": (timestamp + timedelta(seconds=20))
                                .isoformat()
                                .replace("+00:00", "Z"),
                                "level": "ERROR",
                                "service": service,
                                "message": "background job retry exceeded",
                            }
                        )
                    )

        spike_start = now - timedelta(minutes=45)
        for idx in range(18):
            lines.append(
                json.dumps(
                    {
                        "timestamp": (spike_start + timedelta(seconds=idx * 12))
                        .isoformat()
                        .replace("+00:00", "Z"),
                        "level": "ERROR" if idx < 15 else "CRITICAL",
                        "service": "payments",
                        "message": "payment authorization failures spiked",
                        "error_code": "PAYMENT_PROVIDER_TIMEOUT",
                    }
                )
            )

        content = ("\n".join(lines) + "\n").encode("utf-8")
        return self._ingest_content(
            source_type="demo",
            filename="demo-observability-spike.jsonl",
            content=content,
        )

    def reset_runtime_data(self) -> None:
        for model in (Alert, Anomaly, LogEvent, Ingestion):
            self.db.execute(delete(model))
        self.db.commit()

    def _ingest_content(self, *, source_type: str, filename: str, content: bytes) -> Ingestion:
        upload_dir = Path(self.settings.upload_dir)
        upload_dir.mkdir(parents=True, exist_ok=True)

        checksum = sha256(content).hexdigest()
        stored_path = upload_dir / self._stored_filename(filename, checksum)
        stored_path.write_bytes(content)

        text = content.decode("utf-8", errors="replace")
        lines = text.splitlines()
        ingestion = self.ingestions.create(
            Ingestion(
                source_type=source_type,
                filename=filename,
                stored_path=str(stored_path),
                checksum_sha256=checksum,
                status="pending",
                total_lines=len(lines),
            )
        )

        try:
            ingestion_time = ingestion.created_at
            result = parse_lines(lines, ingestion_time=ingestion_time)
            events = [
                self._to_model(parsed, ingestion_id=ingestion.id)
                for parsed in result.events
            ]
            self.log_events.create_many(events)
            return self.ingestions.mark_parsed(
                ingestion,
                total_lines=result.total_lines,
                parsed_events=len(result.events),
                parse_errors=len(result.errors),
            )
        except Exception as exc:
            self.ingestions.mark_failed(ingestion, str(exc))
            raise

    def _to_model(self, parsed: ParsedLogEvent, *, ingestion_id: int) -> LogEvent:
        metadata_json = None
        if parsed.metadata:
            metadata_json = json.dumps(parsed.metadata, sort_keys=True)

        return LogEvent(
            ingestion_id=ingestion_id,
            timestamp=parsed.timestamp,
            service=parsed.service,
            level=parsed.level,
            message=parsed.message,
            raw_line=parsed.raw_line,
            metadata_json=metadata_json,
        )

    def _stored_filename(self, filename: str, checksum: str) -> str:
        safe_name = sub(r"[^A-Za-z0-9_.-]+", "_", Path(filename).name).strip("._")
        if not safe_name:
            safe_name = "uploaded.log"

        timestamp = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
        return f"{timestamp}_{checksum[:12]}_{safe_name}"
