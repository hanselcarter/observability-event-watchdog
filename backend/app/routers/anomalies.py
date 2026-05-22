from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.repositories.anomaly_repository import AnomalyRepository
from app.schemas import AnomalyListResponse, AnomalyRead, IncidentSummaryResponse
from app.services.incident_summary import IncidentSummaryService


router = APIRouter(prefix="/api/anomalies", tags=["anomalies"])


@router.get("", response_model=AnomalyListResponse)
def list_anomalies(
    db: Annotated[Session, Depends(get_db)],
    service: str | None = None,
    severity: str | None = None,
    limit: Annotated[int, Query(ge=1, le=500)] = 100,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> AnomalyListResponse:
    repository = AnomalyRepository(db)
    items = repository.list(
        service=service,
        severity=severity,
        limit=limit,
        offset=offset,
    )
    return AnomalyListResponse(items=items, limit=limit, offset=offset)


@router.get("/{anomaly_id}", response_model=AnomalyRead)
def get_anomaly(
    anomaly_id: int,
    db: Annotated[Session, Depends(get_db)],
) -> AnomalyRead:
    repository = AnomalyRepository(db)
    anomaly = repository.get(anomaly_id)
    if anomaly is None:
        raise HTTPException(status_code=404, detail="Anomaly not found")
    return anomaly


@router.post("/{anomaly_id}/summary", response_model=IncidentSummaryResponse)
def generate_anomaly_summary(
    anomaly_id: int,
    db: Annotated[Session, Depends(get_db)],
    refresh: Annotated[bool, Query()] = False,
) -> IncidentSummaryResponse:
    repository = AnomalyRepository(db)
    anomaly = repository.get(anomaly_id)
    if anomaly is None:
        raise HTTPException(status_code=404, detail="Anomaly not found")

    result = IncidentSummaryService(db).generate_for(anomaly, refresh=refresh)
    return IncidentSummaryResponse(
        anomaly_id=anomaly_id,
        summary_status="generated",
        summary_provider=result.provider,
        summary_text=result.text,
        cached=result.cached,
    )
