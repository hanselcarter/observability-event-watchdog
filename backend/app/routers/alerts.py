from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.repositories.alert_repository import AlertRepository
from app.schemas import AlertListResponse


router = APIRouter(prefix="/api/alerts", tags=["alerts"])


@router.get("", response_model=AlertListResponse)
def list_alerts(
    db: Annotated[Session, Depends(get_db)],
    status: str | None = None,
    limit: Annotated[int, Query(ge=1, le=500)] = 100,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> AlertListResponse:
    repository = AlertRepository(db)
    items = repository.list(status=status, limit=limit, offset=offset)
    return AlertListResponse(items=items, limit=limit, offset=offset)
