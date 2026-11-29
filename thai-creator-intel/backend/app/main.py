"""Thai Creator Intelligence Platform — API entry point.

Start locally:  uvicorn app.main:app --reload
Interactive API docs: http://localhost:8000/docs
"""
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from .config import get_settings
from .database import SessionLocal
from .routers import brands, creators, meta, providers, relationships

settings = get_settings()


@asynccontextmanager
async def lifespan(_: FastAPI):
    settings.validate_for_startup()  # refuses unsafe production config
    if settings.seed_mock_data and not settings.is_production:
        from .seed import seed
        try:
            with SessionLocal() as db:
                seed(db)
        except Exception as e:  # tables missing -> tell the user to run migrations
            print(f"[startup] Mock seed skipped: {e.__class__.__name__}. Did you run 'alembic upgrade head'?")
    yield


app = FastAPI(title="Thai Creator Intelligence API", version="0.1.0", lifespan=lifespan,
              docs_url=None if settings.is_production else "/docs")

app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origin_list, allow_credentials=True,
                   allow_methods=["GET", "POST", "PATCH", "PUT", "DELETE"], allow_headers=["Authorization", "Content-Type"])


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    if settings.is_production:
        response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    return response


@app.get("/health", tags=["health"])
def health():
    return {"status": "ok", "environment": settings.environment, "auth_mode": settings.auth_mode}


for r in (creators, brands, relationships, meta, providers):
    app.include_router(r.router)
