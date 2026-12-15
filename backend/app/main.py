from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.concurrency import run_in_threadpool
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware

from . import models  # noqa: F401
from .config import settings
from .database import Base, engine, is_sqlite
from .routers import auth, dashboard, doctors, patients, reports, xrays


@asynccontextmanager
async def lifespan(_: FastAPI):
    Base.metadata.create_all(bind=engine)
    if not settings.use_mock_ai and not settings.ai_service_url and settings.preload_models:
        from .services.ai_models import registry

        await run_in_threadpool(registry.preload_all)
    yield


app = FastAPI(title="Dentora API", version="1.1.0", lifespan=lifespan)

app.add_middleware(GZipMiddleware, minimum_size=500)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

for r in (auth, doctors, patients, xrays, reports, dashboard):
    app.include_router(r.router)


@app.get("/api/health", tags=["health"])
def health():
    ai_mode = (
        "external"
        if settings.ai_service_url
        else ("mock" if settings.use_mock_ai else "local")
    )
    payload: dict = {
        "status": "ok",
        "database": "sqlite" if is_sqlite else "other",
        "ai_mode": ai_mode,
    }
    if ai_mode == "local":
        from .services.ai_models import registry

        payload["models"] = registry.status()
    return payload
