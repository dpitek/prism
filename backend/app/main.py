"""
main.py — FastAPI application entry point.

Security posture:
  - Rate limiting: 10 req/min global; 5 req/min on /auth/login (slowapi)
  - Security headers: CSP, HSTS (prod), X-Content-Type-Options, Referrer-Policy,
    Permissions-Policy, X-Frame-Options
  - Error sanitization: stack traces suppressed in production
  - Request size cap: 1 MB
  - Startup validation: required secrets checked at boot
  - CORS: explicit origins only
  - Swagger UI: dev-only, JWT Authorize button injected
"""
import logging
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address

from app.config import get_settings
from app.db.database import init_db, SessionLocal
from app.db.seeds import seed_base_pack
from app.api import connections, scans, reports, rules, schedules, keys, notes, auth
from app.scheduler import get_scheduler, load_schedules_from_db

settings = get_settings()
logging.basicConfig(
    level=settings.log_level,
    format="%(asctime)s %(levelname)s %(name)s — %(message)s",
)
logger = logging.getLogger("prism")

# ── Startup secret validation ─────────────────────────────────────────────────

_WEAK_PLACEHOLDERS = {
    "changeme", "changeme123!", "secret", "password",
    "your-secret-here", "replace-me",
}

def _validate_secrets() -> None:
    """Crash fast if required secrets look like defaults or placeholders."""
    problems = []
    if len(settings.app_secret_key) < 32:
        problems.append("APP_SECRET_KEY must be at least 32 characters")
    if settings.app_secret_key.lower() in _WEAK_PLACEHOLDERS:
        problems.append("APP_SECRET_KEY looks like a placeholder — regenerate with ./setup.sh")
    if len(settings.api_key) < 20:
        problems.append("API_KEY is too short — regenerate with ./setup.sh")
    if settings.admin_password.lower() in _WEAK_PLACEHOLDERS:
        problems.append("ADMIN_PASSWORD looks like a placeholder — regenerate with ./setup.sh")
    if problems:
        for p in problems:
            logger.error("SECURITY: %s", p)
        if settings.is_production:
            raise RuntimeError("Refusing to start in production with insecure secrets.")

# ── Rate limiter ──────────────────────────────────────────────────────────────

limiter = Limiter(key_func=get_remote_address, default_limits=["10/minute"])

# ── Lifespan ──────────────────────────────────────────────────────────────────

@asynccontextmanager
async def lifespan(app: FastAPI):
    _validate_secrets()
    logger.info("Starting Prism — initializing database")
    await init_db()
    async with SessionLocal() as db:
        await seed_base_pack(db)

    scheduler = get_scheduler()
    scheduler.start()
    await load_schedules_from_db()
    logger.info("Scheduler started")

    yield

    scheduler.shutdown(wait=False)
    logger.info("Prism shutting down")


# ── App ───────────────────────────────────────────────────────────────────────

app = FastAPI(
    title="Prism — ServiceNow Platform Intelligence",
    version="1.0-alpha",
    docs_url="/docs" if settings.is_development else None,
    openapi_url="/openapi.json" if settings.is_development else None,
    redoc_url=None,
    lifespan=lifespan,
    swagger_ui_parameters={"persistAuthorization": True},
)

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

# ── Middleware — CORS ─────────────────────────────────────────────────────────

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    allow_headers=["Authorization", "Content-Type", "X-API-Key"],
    expose_headers=["X-Request-Duration"],
)

# ── Middleware — request size cap ─────────────────────────────────────────────

_MAX_BODY_BYTES = 1 * 1024 * 1024  # 1 MB

@app.middleware("http")
async def limit_request_size(request: Request, call_next):
    content_length = request.headers.get("content-length")
    if content_length and int(content_length) > _MAX_BODY_BYTES:
        return JSONResponse(status_code=413, content={"detail": "Request body too large (max 1 MB)"})
    return await call_next(request)

# ── Middleware — security headers ─────────────────────────────────────────────

_CSP = (
    "default-src 'self'; "
    "script-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; "   # Swagger UI CDN
    "style-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; "
    "img-src 'self' data: https://cdn.jsdelivr.net; "
    "font-src 'self' https://cdn.jsdelivr.net; "
    "connect-src 'self'; "
    "frame-ancestors 'none';"
)

@app.middleware("http")
async def security_headers(request: Request, call_next):
    start = time.time()
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    response.headers["Content-Security-Policy"] = _CSP
    response.headers["X-Request-Duration"] = f"{(time.time() - start):.4f}s"
    if settings.is_production:
        response.headers["Strict-Transport-Security"] = "max-age=63072000; includeSubDomains"
    # Never advertise the server stack
    if "server" in response.headers:
        del response.headers["server"]
    return response

# ── Global exception handler — sanitize errors in production ──────────────────

@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    logger.exception("Unhandled exception on %s %s", request.method, request.url.path)
    if settings.is_production:
        return JSONResponse(status_code=500, content={"detail": "Internal server error"})
    # Development: let FastAPI's default handler surface the traceback
    raise exc

# ── Routes ���───────────────────────────────────────────────────────────────────

@app.get("/health", tags=["system"])
async def health():
    return {"status": "ok", "env": settings.app_env, "version": "1.0-alpha"}


def _custom_openapi():
    """Inject BearerAuth security scheme so Swagger UI shows an Authorize button."""
    from fastapi.openapi.utils import get_openapi
    if app.openapi_schema:
        return app.openapi_schema
    schema = get_openapi(title=app.title, version=app.version, routes=app.routes)
    schema.setdefault("components", {}).setdefault("securitySchemes", {})["BearerAuth"] = {
        "type": "http",
        "scheme": "bearer",
        "bearerFormat": "JWT",
        "description": "Enter the JWT from **POST /auth/login**",
    }
    for path in schema.get("paths", {}).values():
        for operation in path.values():
            if isinstance(operation, dict):
                operation.setdefault("security", [{"BearerAuth": []}])
    app.openapi_schema = schema
    return schema


app.openapi = _custom_openapi

app.include_router(auth.router,        prefix="/auth",               tags=["auth"])
app.include_router(connections.router, prefix="/api/v1/connections", tags=["connections"])
app.include_router(scans.router,       prefix="/api/v1/scans",       tags=["scans"])
app.include_router(reports.router,     prefix="/api/v1/reports",     tags=["reports"])
app.include_router(rules.router,       prefix="/api/v1/rules",       tags=["rules"])
app.include_router(schedules.router,   prefix="/api/v1/schedules",   tags=["schedules"])
app.include_router(keys.router,        prefix="/api/v1/keys",        tags=["keys"])
app.include_router(notes.router,       prefix="/api/v1/reports",     tags=["notes"])
