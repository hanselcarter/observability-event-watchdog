from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.models import Anomaly, LogEvent
from app.repositories.anomaly_repository import AnomalyRepository
from app.repositories.log_event_repository import LogEventRepository


SECTION_TITLES = (
    "What happened",
    "Likely impact",
    "Remediation",
    "Investigation commands",
)


@dataclass(frozen=True)
class SummaryResult:
    provider: str
    text: str
    cached: bool = False


class IncidentSummaryService:
    def __init__(
        self,
        db: Session,
        settings: Settings | None = None,
        gemini_client: object | None = None,
    ):
        self.db = db
        self.settings = settings or get_settings()
        self.anomalies = AnomalyRepository(db)
        self.log_events = LogEventRepository(db)
        self.gemini_client = gemini_client

    def generate_for(self, anomaly: Anomaly, *, refresh: bool = False) -> SummaryResult:
        if (
            not refresh
            and anomaly.summary_status == "generated"
            and anomaly.summary_provider
            and anomaly.summary_text
        ):
            summary_text = normalize_summary_text(anomaly.summary_text, anomaly)
            if summary_text != anomaly.summary_text:
                anomaly = self.anomalies.save_summary(
                    anomaly,
                    provider=anomaly.summary_provider,
                    summary_text=summary_text,
                )
            return SummaryResult(
                provider=anomaly.summary_provider,
                text=anomaly.summary_text or summary_text,
                cached=True,
            )

        context_events = self.log_events.list_for_service_between(
            service=anomaly.service,
            start=anomaly.bucket_start,
            end=anomaly.bucket_end,
            limit=8,
        )

        try:
            if self.settings.gemini_enabled:
                text = GeminiSummaryProvider(
                    settings=self.settings,
                    client=self.gemini_client,
                ).generate(anomaly, context_events)
                provider = "gemini"
            else:
                text = LocalSummaryProvider().generate(anomaly, context_events)
                provider = "local"
        except Exception:
            text = LocalSummaryProvider().generate(anomaly, context_events)
            provider = "local"

        summary_text = normalize_summary_text(text, anomaly)
        anomaly = self.anomalies.save_summary(
            anomaly,
            provider=provider,
            summary_text=summary_text,
        )
        return SummaryResult(
            provider=anomaly.summary_provider or provider,
            text=anomaly.summary_text or text,
            cached=False,
        )


class LocalSummaryProvider:
    def generate(self, anomaly: Anomaly, events: list[LogEvent]) -> str:
        sample_messages = _sample_messages(events)
        return "\n\n".join(
            [
                "## What happened\n"
                f"{anomaly.service} breached the {anomaly.metric} anomaly threshold. "
                f"The current bucket observed {anomaly.observed_value:g} errors versus "
                f"a rolling baseline of {anomaly.baseline_value:g}, producing a "
                f"z-score of {anomaly.z_score:g}. Severity is {anomaly.severity}.",
                "## Likely impact\n"
                f"Users or downstream services depending on {anomaly.service} may see "
                "higher error rates, failed requests, retries, or degraded latency during "
                f"the window {anomaly.bucket_start.isoformat()} to "
                f"{anomaly.bucket_end.isoformat()}.",
                "## Remediation\n"
                "Check the affected service's recent deploys, dependency health, retry "
                "queues, and provider integrations. If errors continue, roll back the "
                "suspect change or scale the service while isolating the failing path. "
                f"Recent messages: {sample_messages}",
                "## Investigation commands\n"
                f"- curl http://localhost:8000/api/anomalies/{anomaly.id}\n"
                f"- curl \"http://localhost:8000/api/events?service={anomaly.service}&level=ERROR\"\n"
                "- docker compose logs backend",
            ]
        )


class GeminiSummaryProvider:
    def __init__(self, settings: Settings, client: object | None = None):
        self.settings = settings
        self.client = client

    def generate(self, anomaly: Anomaly, events: list[LogEvent]) -> str:
        client = self.client or self._create_client()
        prompt = self._prompt(anomaly, events)
        response = client.models.generate_content(
            model=self.settings.gemini_model,
            contents=prompt,
        )
        text = getattr(response, "text", None)
        if not text:
            raise ValueError("Gemini returned an empty summary")
        return ensure_required_sections(str(text).strip())

    def _create_client(self):
        from google import genai

        return genai.Client(api_key=self.settings.resolved_gemini_api_key)

    def _prompt(self, anomaly: Anomaly, events: list[LogEvent]) -> str:
        event_lines = "\n".join(
            f"- {event.timestamp.isoformat()} {event.level} {event.service}: {event.message}"
            for event in events[:8]
        )
        if not event_lines:
            event_lines = "- No raw event samples available for this anomaly bucket."

        return f"""
You are an SRE incident summarizer. Produce a concise incident summary with exactly these four Markdown sections:

## What happened
## Likely impact
## Remediation
## Investigation commands

Use this anomaly data:
- Anomaly ID: {anomaly.id}
- Service: {anomaly.service}
- Metric: {anomaly.metric}
- Observed value: {anomaly.observed_value}
- Baseline value: {anomaly.baseline_value}
- Z-score: {anomaly.z_score}
- Severity: {anomaly.severity}
- Window: {anomaly.bucket_start.isoformat()} to {anomaly.bucket_end.isoformat()}

Recent log samples:
{event_lines}

Keep it operational and specific. Under Investigation commands, use only commands that work in this local project:
- curl http://localhost:8000/api/anomalies/{anomaly.id}
- curl "http://localhost:8000/api/events?service={anomaly.service}&level=ERROR"
- docker compose logs backend
""".strip()


def ensure_required_sections(text: str) -> str:
    missing_sections = [title for title in SECTION_TITLES if f"## {title}" not in text]
    if not missing_sections:
        return text

    return "\n\n".join(
        [
            "## What happened\n" + text.strip(),
            "## Likely impact\nImpact requires operator review because the provider did not return a structured impact section.",
            "## Remediation\nReview the anomaly details, inspect recent logs, and verify service dependencies.",
            "## Investigation commands\n- curl http://localhost:8000/api/anomalies\n- docker compose logs backend",
        ]
    )


def normalize_summary_text(text: str, anomaly: Anomaly) -> str:
    text = ensure_required_sections(text)
    marker = "## Investigation commands"
    before, separator, _after = text.partition(marker)
    if not separator:
        before = text

    return "\n\n".join(
        [
            before.rstrip(),
            marker + "\n" + project_investigation_commands(anomaly),
        ]
    )


def project_investigation_commands(anomaly: Anomaly) -> str:
    return "\n".join(
        [
            f"- curl http://localhost:8000/api/anomalies/{anomaly.id}",
            f"- curl \"http://localhost:8000/api/events?service={anomaly.service}&level=ERROR\"",
            "- docker compose logs backend",
        ]
    )


def _sample_messages(events: list[LogEvent]) -> str:
    messages = [event.message for event in events[:3]]
    if not messages:
        return "no event samples available"
    return "; ".join(messages)
