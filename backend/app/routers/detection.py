from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas import DetectionRunResponse
from app.services.anomaly_detector import AnomalyDetector


router = APIRouter(prefix="/api", tags=["detection"])


@router.post("/detect", response_model=DetectionRunResponse)
def run_detection(db: Annotated[Session, Depends(get_db)]) -> DetectionRunResponse:
    result = AnomalyDetector(db).run()
    return DetectionRunResponse(
        scanned_events=result.scanned_events,
        created_anomalies=len(result.anomalies),
        created_alerts=result.created_alerts,
        anomalies=result.anomalies,
    )
