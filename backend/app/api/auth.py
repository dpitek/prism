"""
api/auth.py — UI authentication.

POST /auth/login        → validates credentials (DB user or bootstrap env-var), returns JWT
GET  /auth/me           → validates JWT, returns current user info
POST /auth/setup        → first-login profile setup: create DB user, set credentials
POST /auth/change-password → change password for current user

Password storage: bcrypt (cost=12) via passlib. Never plaintext.
Bootstrap: env-var admin_password used only when no DB user exists yet.
"""
import re
from datetime import datetime, timedelta, timezone

import logging

import bcrypt
import jwt
from fastapi import APIRouter, Header, HTTPException, Request
from pydantic import BaseModel, field_validator
from sqlalchemy import select

logger = logging.getLogger("prism.auth")

from app.config import get_settings
from app.db.database import SessionLocal
from app.models.user import User, MAX_FAILED_ATTEMPTS, LOCKOUT_MINUTES

from slowapi import Limiter
from slowapi.util import get_remote_address

router = APIRouter(tags=["auth"])
_limiter = Limiter(key_func=get_remote_address)

_ALGORITHM = "HS256"
_TOKEN_TTL_HOURS = 8

# bcrypt with cost factor 12 — strong, industry-standard adaptive hashing
_BCRYPT_ROUNDS = 12

_PASSWORD_POLICY = re.compile(r'^(?=.*[!@#$%^&*()_+\-=\[\]{};\':"\\|,.<>\/?]).{8,}$')


# ── Password helpers ──────────────────────────────────────────────────────────

def hash_password(plain: str) -> str:
    return bcrypt.hashpw(plain.encode(), bcrypt.gensalt(rounds=_BCRYPT_ROUNDS)).decode()


def verify_password(plain: str, hashed: str) -> bool:
    return bcrypt.checkpw(plain.encode(), hashed.encode())


def validate_password_policy(password: str) -> None:
    """Raises ValueError if password doesn't meet complexity requirements."""
    if not _PASSWORD_POLICY.match(password):
        raise ValueError(
            "Password must be at least 8 characters and contain at least one special character "
            "(!@#$%^&*()_+-=[]{};\\':\"|,.<>/?)"
        )


# ── JWT helpers ───────────────────────────────────────────────────────────────

def create_access_token(username: str, setup_required: bool = False) -> str:
    settings = get_settings()
    now = datetime.now(timezone.utc)
    payload = {
        "sub": username,
        "iat": now,
        "exp": now + timedelta(hours=_TOKEN_TTL_HOURS),
        "setup": setup_required,
    }
    return jwt.encode(payload, settings.app_secret_key, algorithm=_ALGORITHM)


def decode_access_token(token: str) -> dict:
    """Decode and validate a JWT. Returns full payload or raises 401."""
    settings = get_settings()
    try:
        payload = jwt.decode(token, settings.app_secret_key, algorithms=[_ALGORITHM])
        return payload
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Session expired — please log in again")
    except jwt.PyJWTError:
        raise HTTPException(status_code=401, detail="Invalid token")


def _get_username_from_token(authorization: str | None) -> dict:
    """Extract and decode token from Authorization header."""
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Not authenticated")
    return decode_access_token(authorization.split(" ", 1)[1])


# ── Schemas ───────────────────────────────────────────────────────────────────

class LoginRequest(BaseModel):
    username: str
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    username: str
    setup_required: bool = False


class MeResponse(BaseModel):
    username: str
    email: str | None = None
    title: str | None = None
    role: str = "admin"
    group: str = "admin"
    setup_required: bool = False


class SetupRequest(BaseModel):
    new_username: str
    new_password: str
    confirm_password: str
    email: str
    title: str

    @field_validator("new_password")
    @classmethod
    def password_complexity(cls, v: str) -> str:
        validate_password_policy(v)
        return v

    @field_validator("confirm_password")
    @classmethod
    def passwords_match(cls, v: str, info) -> str:
        if "new_password" in info.data and v != info.data["new_password"]:
            raise ValueError("Passwords do not match")
        return v

    @field_validator("new_username")
    @classmethod
    def username_valid(cls, v: str) -> str:
        v = v.strip()
        if len(v) < 3:
            raise ValueError("Username must be at least 3 characters")
        if not re.match(r'^[a-zA-Z0-9_.-]+$', v):
            raise ValueError("Username may only contain letters, numbers, _ . -")
        return v

    @field_validator("email")
    @classmethod
    def email_valid(cls, v: str) -> str:
        v = v.strip()
        if "@" not in v or "." not in v.split("@")[-1]:
            raise ValueError("Invalid email address")
        return v.lower()

    @field_validator("title")
    @classmethod
    def title_valid(cls, v: str) -> str:
        v = v.strip()
        if len(v) < 2:
            raise ValueError("Title is required")
        return v


class ChangePasswordRequest(BaseModel):
    current_password: str
    new_password: str
    confirm_password: str

    @field_validator("new_password")
    @classmethod
    def password_complexity(cls, v: str) -> str:
        validate_password_policy(v)
        return v

    @field_validator("confirm_password")
    @classmethod
    def passwords_match(cls, v: str, info) -> str:
        if "new_password" in info.data and v != info.data["new_password"]:
            raise ValueError("Passwords do not match")
        return v


# ── Endpoints ─────────────────────────────────────────────────────────────────

@router.post("/login", response_model=TokenResponse)
@_limiter.limit("5/minute")
async def login(req: LoginRequest, request: Request):
    """
    Rate-limited: 5 attempts/minute per IP.
    Account lockout: 5 consecutive failures → 15-minute lockout.
    Bootstrap env-var login disabled once any DB user exists.
    """

    from slowapi.util import get_remote_address
    settings = get_settings()
    setup_required = False
    client_ip = get_remote_address(request)

    async with SessionLocal() as db:
        from sqlalchemy import func
        user_count = (await db.execute(select(func.count()).select_from(User))).scalar()
        db_user = (
            await db.execute(select(User).where(User.username == req.username))
        ).scalar_one_or_none()

    system_initialized = user_count > 0

    if system_initialized:
        # Permanent bootstrap lockout — only DB users may log in
        if not db_user:
            logger.warning("Login failed — unknown user '%s' from %s", req.username, client_ip)
            raise HTTPException(status_code=401, detail="Invalid username or password")

        # Account lockout check
        if db_user.is_locked():
            logger.warning("Login blocked — account '%s' locked until %s (from %s)",
                           req.username, db_user.locked_until, client_ip)
            raise HTTPException(
                status_code=429,
                detail=f"Account locked after too many failed attempts. Try again after {LOCKOUT_MINUTES} minutes.",
            )

        if not verify_password(req.password, db_user.password_hash):
            # Increment failure counter, lock if threshold reached
            async with SessionLocal() as db:
                user = (await db.execute(select(User).where(User.username == req.username))).scalar_one_or_none()
                if user:
                    user.failed_login_attempts += 1
                    if user.failed_login_attempts >= MAX_FAILED_ATTEMPTS:
                        user.locked_until = datetime.now(timezone.utc) + timedelta(minutes=LOCKOUT_MINUTES)
                        logger.warning("Account '%s' locked after %d failed attempts from %s",
                                       req.username, user.failed_login_attempts, client_ip)
                    await db.commit()
            logger.warning("Login failed — wrong password for '%s' from %s", req.username, client_ip)
            raise HTTPException(status_code=401, detail="Invalid username or password")

        setup_required = db_user.must_change_password

        # Successful login — reset failure counter
        async with SessionLocal() as db:
            user = (await db.execute(select(User).where(User.username == req.username))).scalar_one_or_none()
            if user:
                user.last_login_at = datetime.now(timezone.utc)
                user.failed_login_attempts = 0
                user.locked_until = None
                await db.commit()

        logger.info("Login success — '%s' from %s", req.username, client_ip)
    else:
        # Bootstrap path: no DB users yet — check env-var credentials only
        ok_user = req.username == settings.admin_username
        ok_pass = req.password == settings.admin_password
        if not (ok_user and ok_pass):
            logger.warning("Bootstrap login failed for '%s' from %s", req.username, client_ip)
            raise HTTPException(status_code=401, detail="Invalid username or password")
        setup_required = True

    token = create_access_token(req.username, setup_required=setup_required)
    return TokenResponse(access_token=token, username=req.username, setup_required=setup_required)


@router.get("/me", response_model=MeResponse)
async def me(authorization: str | None = Header(default=None)):
    """Validate the current session. Returns current user info."""
    payload = _get_username_from_token(authorization)
    username = payload["sub"]
    setup_required = payload.get("setup", False)

    async with SessionLocal() as db:
        db_user = (
            await db.execute(select(User).where(User.username == username))
        ).scalar_one_or_none()

    if db_user:
        return MeResponse(
            username=db_user.username,
            email=db_user.email,
            title=db_user.title,
            role=db_user.role,
            group=db_user.group,
            setup_required=db_user.must_change_password,
        )
    return MeResponse(username=username, setup_required=setup_required)


@router.post("/setup", response_model=TokenResponse)
async def setup(req: SetupRequest, authorization: str | None = Header(default=None)):
    """
    First-login profile setup. Creates a DB user with the provided credentials.
    Requires a valid JWT (issued from the bootstrap env-var login).
    Returns a fresh token for the new username.
    """
    payload = _get_username_from_token(authorization)
    old_username = payload["sub"]

    # Ensure setup flag was set (must come from bootstrap or must_change_password)
    if not payload.get("setup", False):
        raise HTTPException(status_code=403, detail="Setup not required for this account")

    async with SessionLocal() as db:
        # Check if target username already taken (by someone other than current user)
        existing = (
            await db.execute(select(User).where(User.username == req.new_username))
        ).scalar_one_or_none()
        if existing and existing.username != old_username:
            raise HTTPException(status_code=409, detail="Username already taken")

        # Remove any prior bootstrap placeholder for this old username
        old_record = (
            await db.execute(select(User).where(User.username == old_username))
        ).scalar_one_or_none()
        if old_record:
            await db.delete(old_record)
            await db.flush()

        new_user = User(
            username=req.new_username,
            password_hash=hash_password(req.new_password),
            email=req.email,
            title=req.title,
            group="admin",
            role="admin",
            must_change_password=False,
        )
        db.add(new_user)
        await db.commit()

    token = create_access_token(req.new_username, setup_required=False)
    return TokenResponse(access_token=token, username=req.new_username, setup_required=False)


@router.post("/change-password", response_model=TokenResponse)
async def change_password(
    req: ChangePasswordRequest,
    authorization: str | None = Header(default=None),
):
    """Change password for the currently authenticated DB user."""
    payload = _get_username_from_token(authorization)
    username = payload["sub"]

    async with SessionLocal() as db:
        db_user = (
            await db.execute(select(User).where(User.username == username))
        ).scalar_one_or_none()

    if not db_user:
        raise HTTPException(status_code=404, detail="User not found — complete setup first")

    if not verify_password(req.current_password, db_user.password_hash):
        raise HTTPException(status_code=401, detail="Current password is incorrect")

    async with SessionLocal() as db:
        db_user2 = (
            await db.execute(select(User).where(User.username == username))
        ).scalar_one_or_none()
        if db_user2:
            db_user2.password_hash = hash_password(req.new_password)
            db_user2.must_change_password = False
            await db.commit()

    token = create_access_token(username, setup_required=False)
    return TokenResponse(access_token=token, username=username, setup_required=False)
