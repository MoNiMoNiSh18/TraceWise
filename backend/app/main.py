from fastapi import FastAPI

from app.core.config import settings
from app.api.v1.health import router as health_router
from app.api.v1.ingestion import router as ingestion_router
from app.api.v1.telemetry_query import router as telemetry_query_router
from app.api.v1.anomalies import router as anomalies_router
from app.api.v1.incidents import router as incidents_router
from app.api.v1.dependencies import router as dependencies_router
from app.api.v1.root_causes import router as root_causes_router
from fastapi.middleware.cors import CORSMiddleware
from app.api.v1.services import router as services_router

app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="AI-powered Cloud Reliability and Root-Cause Intelligence"
)
print("TraceWise allowed CORS origins:", settings.cors_origins_list)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=False,
    allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "X-API-Key"],
)


app.include_router(
    health_router,
    prefix=settings.API_V1_PREFIX,
    tags=["Health"]
)

app.include_router(
    services_router,
    prefix=settings.API_V1_PREFIX,
)

app.include_router(
    ingestion_router,
    prefix=settings.API_V1_PREFIX,
)

app.include_router(
    telemetry_query_router,
    prefix=settings.API_V1_PREFIX,
)

app.include_router(
    anomalies_router,
    prefix=settings.API_V1_PREFIX,
)

app.include_router(
    incidents_router,
    prefix=settings.API_V1_PREFIX,
)

app.include_router(
    dependencies_router,
    prefix=settings.API_V1_PREFIX,
)

app.include_router(
    root_causes_router,
    prefix=settings.API_V1_PREFIX,
)

@app.get("/")
def root():
    return {
        "message": "Welcome to TraceWise API",
        "version": settings.APP_VERSION
    }