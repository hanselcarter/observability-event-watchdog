from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.config import get_settings
from app.database import init_db
from app.routers import alerts, anomalies, dashboard, detection, events, health, ingestions


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


settings = get_settings()

app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    lifespan=lifespan,
)

app.include_router(health.router)
app.include_router(ingestions.router)
app.include_router(events.router)
app.include_router(detection.router)
app.include_router(anomalies.router)
app.include_router(alerts.router)
app.include_router(dashboard.router)
