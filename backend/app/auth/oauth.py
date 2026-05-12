"""
auth/oauth.py — ServiceNow authentication handlers for all supported grant types.
- Tokens fetched fresh, stored encrypted, rotated automatically
- Zero plaintext secrets in memory longer than necessary
"""
import base64
import httpx
from datetime import datetime, timedelta
from cryptography.fernet import Fernet
from app.config import get_settings

settings = get_settings()
_fernet = Fernet(settings.encryption_key.encode())

_TEST_TABLE = "sys_user"
_TEST_PARAMS = {"sysparm_limit": 1, "sysparm_fields": "sys_id"}


def encrypt_value(value: str) -> str:
    return _fernet.encrypt(value.encode()).decode()


def decrypt_value(encrypted: str) -> str:
    return _fernet.decrypt(encrypted.encode()).decode()


# Back-compat aliases
encrypt_token = encrypt_value
decrypt_token = decrypt_value


async def fetch_oauth_token(instance_url: str, client_id: str, client_secret: str) -> dict:
    """OAuth 2.0 Client Credentials grant."""
    return await _fetch_token(instance_url, {
        "grant_type": "client_credentials",
        "client_id": client_id,
        "client_secret": client_secret,
    })


async def fetch_oauth_password_token(
    instance_url: str, client_id: str, client_secret: str, username: str, password: str
) -> dict:
    """OAuth 2.0 Resource Owner Password Credentials grant."""
    return await _fetch_token(instance_url, {
        "grant_type": "password",
        "client_id": client_id,
        "client_secret": client_secret,
        "username": username,
        "password": password,
    })


async def _fetch_token(instance_url: str, data: dict) -> dict:
    token_url = f"{instance_url.rstrip('/')}/oauth_token.do"
    async with httpx.AsyncClient(timeout=15.0) as client:
        response = await client.post(token_url, data=data, headers={"Accept": "application/json"})
        response.raise_for_status()
        payload = response.json()
    expires_in = payload.get("expires_in", 1800)
    return {
        "access_token": payload["access_token"],
        "expires_at": datetime.utcnow() + timedelta(seconds=expires_in - 60),
    }


async def verify_basic_auth(instance_url: str, username: str, password: str) -> None:
    """Validate Basic Auth credentials against a read-only endpoint. Raises on failure."""
    url = f"{instance_url.rstrip('/')}/api/now/table/{_TEST_TABLE}"
    creds = base64.b64encode(f"{username}:{password}".encode()).decode()
    async with httpx.AsyncClient(timeout=15.0) as client:
        response = await client.get(
            url, params=_TEST_PARAMS,
            headers={"Authorization": f"Basic {creds}", "Accept": "application/json"},
        )
        response.raise_for_status()


async def verify_bearer_token(instance_url: str, token: str) -> None:
    """Validate a bearer token against a read-only endpoint. Raises on failure."""
    url = f"{instance_url.rstrip('/')}/api/now/table/{_TEST_TABLE}"
    async with httpx.AsyncClient(timeout=15.0) as client:
        response = await client.get(
            url, params=_TEST_PARAMS,
            headers={"Authorization": f"Bearer {token}", "Accept": "application/json"},
        )
        response.raise_for_status()
