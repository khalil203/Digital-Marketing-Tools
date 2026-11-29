"""Thai Creator Intelligence Platform — API entry point.

Start locally:  uvicorn app.main:app --reload
Interactive API docs: http://localhost:8000/docs  (disabled in production)
"""
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from .config import get_settings
from .database import SessionLocal
from .ratelimit import RateLimitMiddleware
from .routers import (admin, brands, campaigns, creators, crm, intel, login, meta, providers, relationships,
                      reports, submissions)

settings = get_settings()


@asynccontextmanager
async def lifespan(_: FastAPI):
    settings.validate_for_startup()  # refuses unsafe production config
    from .seed import ensure_categories, seed
    try:
        with SessionLocal() as db:
            ensure_categories(db)
            if settings.seed_mock_data and not settings.is_production:
                seed(db)
    except Exception as e:  # tables missing -> tell the user to run migrations
        print(f"[startup] Startup data skipped: {e.__class__.__name__}. Did you run 'alembic upgrade head'?")
    yield


app = FastAPI(title="Thai Creator Intelligence API", version="1.0.0", lifespan=lifespan,
              docs_url=None if settings.is_production else "/docs", redoc_url=None,
              openapi_url=None if settings.is_production else "/openapi.json")

app.add_middleware(RateLimitMiddleware, per_minute=settings.rate_limit_per_minute,
                   stricter={"/api/public/": 10, "/api/research/fetch": 20, "/api/creators/export": 20,
                             "/api/reports/": 60})
app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origin_list, allow_credentials=True,
                   allow_methods=["GET", "POST", "PATCH", "PUT", "DELETE"],
                   allow_headers=["Authorization", "Content-Type"])


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Cache-Control"] = response.headers.get("Cache-Control", "no-store")
    if settings.is_production:
        response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    return response


@app.get("/health", tags=["health"])
def health():
    return {"status": "ok", "environment": settings.environment, "auth_mode": settings.auth_mode}


for r in (creators, brands, relationships, meta, providers, submissions, intel, campaigns, crm, reports, admin, login):
    app.include_router(r.router)
