from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.repositories.log_event_repository import LogEventRepository
from app.schemas import LogEventListResponse


router = APIRouter(prefix="/api/events", tags=["events"])


@router.get("", response_model=LogEventListResponse)
def list_events(
    db: Annotated[Session, Depends(get_db)],
    service: str | None = None,
    level: str | None = None,
    since_minutes: Annotated[int | None, Query(ge=1)] = None,
    limit: Annotated[int, Query(ge=1, le=1000)] = 100,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> LogEventListResponse:
    repository = LogEventRepository(db)
    items = repository.list(
        service=service,
        level=level,
        since_minutes=since_minutes,
        limit=limit,
        offset=offset,
    )
    return LogEventListResponse(items=items, limit=limit, offset=offset)
