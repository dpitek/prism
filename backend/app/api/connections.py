"""
api/connections.py — CRUD for ServiceNow instance connections.
Supports all ServiceNow auth types. Credentials are encrypted at rest; never returned in responses.
"""
import logging
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, model_validator
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_api_key
from app.auth.oauth import (
    encrypt_value, decrypt_value,
    fetch_oauth_token, fetch_oauth_password_token,
    verify_basic_auth, verify_bearer_token,
)
from app.db.database import get_db
from app.models.connection import SNConnection, ConnectionStatus, AuthType

logger = logging.getLogger("prism.connections")
router = APIRouter(dependencies=[Depends(require_api_key)])


class CreateConnectionRequest(BaseModel):
    instance_url: str
    label: str
    auth_type: str = "oauth_client_credentials"

    # OAuth Client Credentials + OAuth Password Grant
    client_id: str | None = None
    client_secret: str | None = None

    # OAuth Password Grant + Basic Auth
    username: str | None = None
    password: str | None = None

    # Bearer Token
    bearer_token: str | None = None

    @model_validator(mode="after")
    def validate_credentials(self):
        t = self.auth_type
        if t == "oauth_client_credentials":
            if not self.client_id or not self.client_secret:
                raise ValueError("client_id and client_secret are required for OAuth Client Credentials")
        elif t == "oauth_password":
            if not self.client_id or not self.client_secret:
                raise ValueError("client_id and client_secret are required for OAuth Password Grant")
            if not self.username or not self.password:
                raise ValueError("username and password are required for OAuth Password Grant")
        elif t == "basic":
            if not self.username or not self.password:
                raise ValueError("username and password are required for Basic Auth")
        elif t == "bearer_token":
            if not self.bearer_token:
                raise ValueError("bearer_token is required for Bearer Token auth")
        else:
            raise ValueError(f"Unknown auth_type: {t}")
        return self


class ConnectionResponse(BaseModel):
    id: str
    instance_url: str
    label: str
    auth_type: str
    username: str | None
    status: str
    created_at: datetime
    last_verified_at: datetime | None
    last_used_at: datetime | None

    model_config = {"from_attributes": True}


async def _validate_and_fetch_token(req: CreateConnectionRequest) -> dict | None:
    """Validates credentials and returns token info for OAuth types, None for direct-auth types."""
    try:
        if req.auth_type == "oauth_client_credentials":
            return await fetch_oauth_token(req.instance_url, req.client_id, req.client_secret)
        elif req.auth_type == "oauth_password":
            return await fetch_oauth_password_token(
                req.instance_url, req.client_id, req.client_secret, req.username, req.password
            )
        elif req.auth_type == "basic":
            await verify_basic_auth(req.instance_url, req.username, req.password)
            return None
        elif req.auth_type == "bearer_token":
            await verify_bearer_token(req.instance_url, req.bearer_token)
            return None
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Authentication validation failed: {e}")


def _build_connection(req: CreateConnectionRequest, token_result: dict | None) -> SNConnection:
    conn = SNConnection(
        instance_url=req.instance_url.rstrip("/"),
        label=req.label,
        auth_type=AuthType(req.auth_type),
        status=ConnectionStatus.ACTIVE,
        last_verified_at=datetime.now(timezone.utc),
    )
    if req.auth_type in ("oauth_client_credentials", "oauth_password"):
        conn.client_id = req.client_id
        conn.encrypted_client_secret = encrypt_value(req.client_secret)
    if req.auth_type in ("oauth_password", "basic"):
        conn.username = req.username
        conn.encrypted_password = encrypt_value(req.password)
    if req.auth_type == "bearer_token":
        conn.encrypted_bearer_token = encrypt_value(req.bearer_token)
    if token_result:
        conn.encrypted_token = encrypt_value(token_result["access_token"])
        conn.token_expires_at = token_result["expires_at"]
    return conn


@router.post("/", response_model=ConnectionResponse, status_code=201)
async def create_connection(req: CreateConnectionRequest, db: AsyncSession = Depends(get_db)):
    """Register a new ServiceNow instance. Validates credentials before storing."""
    token_result = await _validate_and_fetch_token(req)
    conn = _build_connection(req, token_result)
    db.add(conn)
    await db.commit()
    await db.refresh(conn)
    logger.info("Connection created: %s (%s) via %s", conn.label, conn.id, conn.auth_type)
    return conn


@router.get("/", response_model=list[ConnectionResponse])
async def list_connections(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(SNConnection).order_by(SNConnection.created_at.desc()))
    return result.scalars().all()


@router.get("/{connection_id}", response_model=ConnectionResponse)
async def get_connection(connection_id: str, db: AsyncSession = Depends(get_db)):
    conn = await db.get(SNConnection, connection_id)
    if not conn:
        raise HTTPException(status_code=404, detail="Connection not found")
    return conn


@router.delete("/{connection_id}", status_code=204)
async def delete_connection(connection_id: str, db: AsyncSession = Depends(get_db)):
    conn = await db.get(SNConnection, connection_id)
    if not conn:
        raise HTTPException(status_code=404, detail="Connection not found")
    await db.delete(conn)
    await db.commit()
    logger.info("Connection deleted: %s", connection_id)


@router.post("/{connection_id}/verify", response_model=ConnectionResponse)
async def verify_connection(connection_id: str, db: AsyncSession = Depends(get_db)):
    """Re-test a stored connection and refresh its token if applicable."""
    conn = await db.get(SNConnection, connection_id)
    if not conn:
        raise HTTPException(status_code=404, detail="Connection not found")

    try:
        if conn.auth_type == AuthType.OAUTH_CLIENT_CREDENTIALS:
            client_secret = decrypt_value(conn.encrypted_client_secret)
            token_result = await fetch_oauth_token(conn.instance_url, conn.client_id, client_secret)
            conn.encrypted_token = encrypt_value(token_result["access_token"])
            conn.token_expires_at = token_result["expires_at"]
        elif conn.auth_type == AuthType.OAUTH_PASSWORD:
            client_secret = decrypt_value(conn.encrypted_client_secret)
            password = decrypt_value(conn.encrypted_password)
            token_result = await fetch_oauth_password_token(
                conn.instance_url, conn.client_id, client_secret, conn.username, password
            )
            conn.encrypted_token = encrypt_value(token_result["access_token"])
            conn.token_expires_at = token_result["expires_at"]
        elif conn.auth_type == AuthType.BASIC:
            password = decrypt_value(conn.encrypted_password)
            await verify_basic_auth(conn.instance_url, conn.username, password)
        elif conn.auth_type == AuthType.BEARER_TOKEN:
            token = decrypt_value(conn.encrypted_bearer_token)
            await verify_bearer_token(conn.instance_url, token)

        conn.status = ConnectionStatus.ACTIVE
        conn.last_verified_at = datetime.now(timezone.utc)
    except HTTPException:
        raise
    except Exception as e:
        conn.status = ConnectionStatus.FAILED
        await db.commit()
        raise HTTPException(status_code=400, detail=f"Verification failed: {e}")

    await db.commit()
    await db.refresh(conn)
    return conn
