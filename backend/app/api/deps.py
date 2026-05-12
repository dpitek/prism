"""
deps.py — FastAPI dependencies for authentication.

Two accepted auth methods:
  1. Authorization: Bearer <jwt>   — frontend / UI sessions
  2. X-API-Key: <key>              — programmatic / curl access (unchanged)
"""
import hashlib
from datetime import datetime, timezone

from fastapi import Header, HTTPException, Security
from fastapi.security.api_key import APIKeyHeader

from app.config import get_settings

_api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)


def _hash_key(key: str) -> str:
    return hashlib.sha256(key.encode()).hexdigest()


async def _check_api_key(key: str) -> bool:
    """Returns True if key is valid (env-var or DB). Raises 401 on expired."""
    if not key:
        return False

    # 1. Env-var key — always valid (bootstrap / docker access)
    if key == get_settings().api_key:
        return True

    # 2. DB-stored keys
    try:
        from app.db.database import SessionLocal
        from app.models.api_key import APIKey
        from sqlalchemy import select

        async with SessionLocal() as db:
            row = (
                await db.execute(
                    select(APIKey).where(
                        APIKey.key_hash == _hash_key(key),
                        APIKey.revoked == False,
                    )
                )
            ).scalar_one_or_none()

        if row:
            if row.expires_at and row.expires_at < datetime.now(timezone.utc):
                raise HTTPException(status_code=401, detail="API key expired")
            return True
    except HTTPException:
        raise
    except Exception:
        pass  # DB unavailable — fall through

    return False


async def require_api_key(
    x_api_key: str = Security(_api_key_header),
    authorization: str | None = Header(default=None),
) -> None:
    """
    Accept either:
      - Authorization: Bearer <jwt>
      - X-API-Key: <key>
    """
    # ── JWT Bearer ────────────────────────────────────────────────────────────
    if authorization and authorization.startswith("Bearer "):
        from app.api.auth import decode_access_token
        decode_access_token(authorization.split(" ", 1)[1])  # raises 401 if bad/expired
        return

    # ── X-API-Key ─────────────────────────────────────────────────────────────
    if await _check_api_key(x_api_key):
        return

    raise HTTPException(
        status_code=401,
        detail="Authentication required — provide Authorization: Bearer <token> or X-API-Key",
    )
