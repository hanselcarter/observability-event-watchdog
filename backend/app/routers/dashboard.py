from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas import DashboardSummaryResponse, TimeseriesResponse
from app.services.dashboard_metrics import DashboardMetricsService


router = APIRouter(prefix="/api", tags=["dashboard"])


@router.get("/summary", response_model=DashboardSummaryResponse)
def dashboard_summary(
    db: Annotated[Session, Depends(get_db)],
) -> DashboardSummaryResponse:
    return DashboardSummaryResponse(**DashboardMetricsService(db).summary())


@router.get("/metrics/timeseries", response_model=TimeseriesResponse)
def metrics_timeseries(
    db: Annotated[Session, Depends(get_db)],
    bucket_minutes: Annotated[int, Query(ge=1, le=60)] = 5,
    since_minutes: Annotated[int, Query(ge=1, le=1440)] = 360,
) -> TimeseriesResponse:
    return TimeseriesResponse(
        **DashboardMetricsService(db).timeseries(
            bucket_minutes=bucket_minutes,
            since_minutes=since_minutes,
        )
    )
