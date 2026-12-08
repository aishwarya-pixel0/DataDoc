from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api import (
    machine_learning,
    preprocessing,
    profiling,
    quality,
    recommendations,
    reports,
    upload,
)
from app.core.config import settings
from app.core.exceptions import DataDoctorError
from app.services.dataset_service import dataset_service


@asynccontextmanager
async def lifespan(_app: FastAPI):
    settings.storage_path.mkdir(parents=True, exist_ok=True)
    yield
    dataset_service.cleanup_expired_sessions()


app = FastAPI(
    title="DataDoctor API",
    description="Intelligent Dataset Quality Analysis and Preprocessing Platform",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(DataDoctorError)
async def datadoctor_exception_handler(_request: Request, exc: DataDoctorError) -> JSONResponse:
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "error": {
                "code": exc.error_code,
                "message": exc.message,
                "details": exc.details,
            }
        },
    )


@app.get("/api/health", tags=["Health"])
def health_check() -> dict:
    cleaned = dataset_service.cleanup_expired_sessions()
    return {
        "status": "ok",
        "app": settings.APP_NAME,
        "expired_sessions_cleaned": cleaned,
    }


app.include_router(upload.router, prefix="/api")
app.include_router(profiling.router, prefix="/api")
app.include_router(quality.router, prefix="/api")
app.include_router(preprocessing.router, prefix="/api")
app.include_router(recommendations.router, prefix="/api")
app.include_router(machine_learning.router, prefix="/api")
app.include_router(reports.router, prefix="/api")
