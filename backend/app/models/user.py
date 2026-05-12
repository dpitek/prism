"""
models/user.py — Admin users for UI authentication.

Password storage: bcrypt (cost=12) — never stored in plaintext.
Failed logins tracked for account lockout (5 attempts → 15-minute lockout).
"""
import uuid
from datetime import datetime, timezone
from sqlalchemy import String, Boolean, DateTime, Integer
from sqlalchemy.orm import Mapped, mapped_column
from app.models.connection import Base

# Lockout policy
MAX_FAILED_ATTEMPTS = 5
LOCKOUT_MINUTES = 15


class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(
        String, primary_key=True, default=lambda: str(uuid.uuid4())
    )
    username: Mapped[str] = mapped_column(String, nullable=False, unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String, nullable=False)
    email: Mapped[str | None] = mapped_column(String, nullable=True)
    title: Mapped[str | None] = mapped_column(String, nullable=True)
    group: Mapped[str] = mapped_column(String, nullable=False, default="admin")
    role: Mapped[str] = mapped_column(String, nullable=False, default="admin")
    must_change_password: Mapped[bool] = mapped_column(Boolean, default=False)

    # Brute-force lockout
    failed_login_attempts: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    locked_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
    last_login_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    def is_locked(self) -> bool:
        if self.locked_until is None:
            return False
        return datetime.now(timezone.utc) < self.locked_until
