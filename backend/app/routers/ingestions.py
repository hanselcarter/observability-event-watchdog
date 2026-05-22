from typing import Annotated

from fastapi import APIRouter, Depends, File, Query, UploadFile
from sqlalchemy.orm import Session

from app.database import get_db
from app.repositories.ingestion_repository import IngestionRepository
from app.schemas import IngestionListResponse, IngestionRead
from app.services.ingestion_service import IngestionService


router = APIRouter(prefix="/api/ingestions", tags=["ingestions"])


@router.post("/upload", response_model=IngestionRead)
async def upload_logs(
    file: Annotated[UploadFile, File(...)],
    db: Annotated[Session, Depends(get_db)],
) -> IngestionRead:
    content = await file.read()
    service = IngestionService(db)
    return service.ingest_upload(filename=file.filename or "uploaded.log", content=content)


@router.post("/demo", response_model=IngestionRead)
def generate_demo_data(
    db: Annotated[Session, Depends(get_db)],
    reset: Annotated[bool, Query()] = True,
) -> IngestionRead:
    service = IngestionService(db)
    return service.generate_demo(reset=reset)


@router.get("", response_model=IngestionListResponse)
def list_ingestions(
    db: Annotated[Session, Depends(get_db)],
    limit: Annotated[int, Query(ge=1, le=500)] = 100,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> IngestionListResponse:
    repository = IngestionRepository(db)
    items = repository.list(limit=limit, offset=offset)
    return IngestionListResponse(items=items, limit=limit, offset=offset)
