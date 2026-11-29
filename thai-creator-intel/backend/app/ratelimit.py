"""Simple per-IP rate limiter (sliding one-minute window, in memory).

Good for a single server instance (Render free/starter). If you scale to several
instances later, swap this for a shared store such as Redis.
"""
import time
from collections import defaultdict, deque

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse

EXEMPT = {"/health"}


class RateLimitMiddleware(BaseHTTPMiddleware):
    def __init__(self, app, per_minute: int, stricter: dict[str, int] | None = None):
        super().__init__(app)
        self.per_minute = per_minute
        self.stricter = stricter or {}  # path prefix -> limit (e.g. public forms, AI)
        self.hits: dict[tuple[str, str], deque] = defaultdict(deque)

    def _client_ip(self, request: Request) -> str:
        # Use the LAST X-Forwarded-For entry: it is appended by the host's own proxy (Render).
        # Earlier entries can be typed in by the client and must not be trusted.
        fwd = request.headers.get("x-forwarded-for")
        return fwd.split(",")[-1].strip() if fwd else (request.client.host if request.client else "unknown")

    async def dispatch(self, request: Request, call_next):
        if self.per_minute <= 0 or request.url.path in EXEMPT or request.method == "OPTIONS":
            return await call_next(request)
        bucket, limit = "all", self.per_minute
        for prefix, lim in self.stricter.items():
            if request.url.path.startswith(prefix):
                bucket, limit = prefix, lim
                break
        key = (self._client_ip(request), bucket)
        now = time.monotonic()
        q = self.hits[key]
        while q and now - q[0] > 60:
            q.popleft()
        if len(q) >= limit:
            retry = int(60 - (now - q[0])) + 1
            return JSONResponse({"detail": "Too many requests — please slow down."}, status_code=429,
                                headers={"Retry-After": str(retry)})
        q.append(now)
        if len(self.hits) > 50_000:  # keep memory bounded
            self.hits.clear()
        return await call_next(request)
