"""
models/connection.py — ServiceNow instance connection model.
Credentials are never stored in plaintext. All secrets live encrypted via Fernet.
"""
import uuid
from datetime import datetime, timezone
from enum import Enum
from sqlalchemy import String, DateTime, Enum as SAEnum
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class ConnectionStatus(str, Enum):
    PENDING = "pending"
    ACTIVE = "active"
    FAILED = "failed"
    REVOKED = "revoked"


class AuthType(str, Enum):
    OAUTH_CLIENT_CREDENTIALS = "oauth_client_credentials"
    OAUTH_PASSWORD = "oauth_password"
    BASIC = "basic"
    BEARER_TOKEN = "bearer_token"


class SNConnection(Base):
    """
    Represents a connected ServiceNow instance.
    Supports all ServiceNow REST API auth methods:
      - OAuth 2.0 Client Credentials (machine-to-machine)
      - OAuth 2.0 Password Grant (user + OAuth app)
      - Basic Auth (username + password, no OAuth app required)
      - Bearer Token (pre-obtained token or PAT)
    """
    __tablename__ = "sn_connections"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    instance_url: Mapped[str] = mapped_column(String, nullable=False)
    label: Mapped[str] = mapped_column(String, nullable=False)
    auth_type: Mapped[AuthType] = mapped_column(SAEnum(AuthType), nullable=False, default=AuthType.OAUTH_CLIENT_CREDENTIALS)
    status: Mapped[ConnectionStatus] = mapped_column(SAEnum(ConnectionStatus), default=ConnectionStatus.PENDING)

    # OAuth Client Credentials + OAuth Password Grant
    client_id: Mapped[str | None] = mapped_column(String, nullable=True)
    encrypted_client_secret: Mapped[str | None] = mapped_column(String, nullable=True)

    # OAuth Password Grant + Basic Auth
    username: Mapped[str | None] = mapped_column(String, nullable=True)
    encrypted_password: Mapped[str | None] = mapped_column(String, nullable=True)

    # Bearer Token
    encrypted_bearer_token: Mapped[str | None] = mapped_column(String, nullable=True)

    # Cached OAuth token (OAuth types only — refreshed automatically)
    encrypted_token: Mapped[str | None] = mapped_column(String, nullable=True)
    token_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    last_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
