from contextlib import asynccontextmanager
from pathlib import Path
import time

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse

from app.api import admin, auth, authority, complaints, notifications, officer
from app.core.config import settings
from app.core.deps import global_rate_limiter
from app.database.demo_seed import seed_demo_complaints
from app.database.init_db import init_database
from app.database.session import SessionLocal


@asynccontextmanager
async def lifespan(_app: FastAPI):
    settings.storage_path
    init_database()
    db = SessionLocal()
    try:
        seed_demo_complaints(db)
    finally:
        db.close()
    yield


app = FastAPI(
    title="CivicVision AI API",
    description="AI-Powered Road Damage & Civic Issue Detection Platform for Smart India Hackathon",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def rate_limit_and_timing_middleware(request: Request, call_next):
    client_ip = request.client.host if request.client else "unknown"
    try:
        global_rate_limiter.check(f"global:{client_ip}")
    except HTTPException as exc:
        return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})
    start = time.perf_counter()
    response = await call_next(request)
    elapsed_ms = round((time.perf_counter() - start) * 1000.0, 2)
    response.headers["X-Process-Time-Ms"] = str(elapsed_ms)
    return response


@app.get("/api/health", tags=["Health"])
def health_check():
    weights_exist = Path(settings.YOLO_MODEL_PATH).exists()
    return {
        "status": "ok",
        "app": settings.APP_NAME,
        "environment": settings.APP_ENV,
        "ai_mode": "yolo_custom" if weights_exist else "demo_cv_feature_mode",
        "database_driver": settings.DATABASE_URL.split(":")[0],
    }


@app.get("/api/files/{file_path:path}", tags=["Files"])
def serve_stored_file(file_path: str):
    """Safely serve uploaded, annotated, or repair evidence images without path traversal."""
    storage_root = settings.storage_path.resolve()
    target = (storage_root / file_path).resolve()
    if not str(target).startswith(str(storage_root)) or not target.is_file():
        raise HTTPException(status_code=404, detail="Requested image file was not found.")
    return FileResponse(target)


app.include_router(auth.router)
app.include_router(complaints.router)
app.include_router(authority.router)
app.include_router(officer.router)
app.include_router(admin.router)
app.include_router(notifications.router)
