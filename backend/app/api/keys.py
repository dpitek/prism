"""
api/keys.py — Named API key management.
Keys are SHA-256 hashed at rest. Full key shown only at creation.
"""
import hashlib
import logging
import secrets
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_api_key
from app.db.database import get_db
from app.models.api_key import APIKey

logger = logging.getLogger("prism.keys")
router = APIRouter(dependencies=[Depends(require_api_key)])


def _hash_key(key: str) -> str:
    return hashlib.sha256(key.encode()).hexdigest()


def _generate_key() -> str:
    return "prism_" + secrets.token_hex(32)


class CreateKeyRequest(BaseModel):
    name: str
    role: str = "admin"
    expires_at: datetime | None = None


class KeyResponse(BaseModel):
    id: str
    name: str
    key_prefix: str
    role: str
    created_at: datetime
    expires_at: datetime | None
    last_used_at: datetime | None
    revoked: bool

    model_config = {"from_attributes": True}


class CreateKeyResponse(KeyResponse):
    key: str  # returned ONCE on creation


@router.post("/", response_model=CreateKeyResponse, status_code=201)
async def create_key(req: CreateKeyRequest, db: AsyncSession = Depends(get_db)):
    if req.role not in ("admin", "read"):
        raise HTTPException(status_code=422, detail="role must be 'admin' or 'read'")

    raw_key = _generate_key()
    api_key = APIKey(
        name=req.name,
        key_prefix=raw_key[:16],
        key_hash=_hash_key(raw_key),
        role=req.role,
        expires_at=req.expires_at,
    )
    db.add(api_key)
    await db.commit()
    await db.refresh(api_key)
    logger.info("API key created: %s (%s)", api_key.name, api_key.id)
    return CreateKeyResponse(**KeyResponse.model_validate(api_key).model_dump(), key=raw_key)


@router.get("/", response_model=list[KeyResponse])
async def list_keys(db: AsyncSession = Depends(get_db)):
    rows = (await db.execute(select(APIKey).order_by(APIKey.created_at.desc()))).scalars().all()
    return rows


@router.delete("/{key_id}", status_code=204)
async def revoke_key(key_id: str, db: AsyncSession = Depends(get_db)):
    key = await db.get(APIKey, key_id)
    if not key:
        raise HTTPException(status_code=404, detail="Key not found")
    key.revoked = True
    await db.commit()
    logger.info("API key revoked: %s", key.name)
