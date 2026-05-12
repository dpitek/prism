"""
connectors/servicenow.py — Read-only ServiceNow REST client.
- All requests are GET only. No writes to customer instances. Ever.
- Supports all ServiceNow auth types: OAuth CC, OAuth Password, Basic, Bearer Token.
- Token auto-refresh for OAuth types.
"""
import base64
import httpx
from datetime import datetime
from app.auth.oauth import fetch_oauth_token, fetch_oauth_password_token


class ServiceNowClient:
    """
    Thin, secure REST client for ServiceNow Table API.
    Instantiate per-scan, dispose after. Don't hold long-lived instances.
    """

    def __init__(self, instance_url: str, auth_type: str, **credentials):
        self.instance_url = instance_url.rstrip("/")
        self.auth_type = auth_type
        self._creds = credentials
        self._access_token: str | None = None
        self._token_expires_at: datetime | None = None

    @classmethod
    def from_connection(cls, conn, decrypt_fn) -> "ServiceNowClient":
        """Build a client from a stored SNConnection record."""
        if conn.auth_type.value == "oauth_client_credentials":
            return cls(conn.instance_url, conn.auth_type.value,
                       client_id=conn.client_id,
                       client_secret=decrypt_fn(conn.encrypted_client_secret))
        elif conn.auth_type.value == "oauth_password":
            return cls(conn.instance_url, conn.auth_type.value,
                       client_id=conn.client_id,
                       client_secret=decrypt_fn(conn.encrypted_client_secret),
                       username=conn.username,
                       password=decrypt_fn(conn.encrypted_password))
        elif conn.auth_type.value == "basic":
            return cls(conn.instance_url, conn.auth_type.value,
                       username=conn.username,
                       password=decrypt_fn(conn.encrypted_password))
        elif conn.auth_type.value == "bearer_token":
            return cls(conn.instance_url, conn.auth_type.value,
                       token=decrypt_fn(conn.encrypted_bearer_token))
        else:
            raise ValueError(f"Unknown auth_type: {conn.auth_type}")

    async def _ensure_token(self):
        if self.auth_type == "basic":
            return  # no token — auth header built per-request
        if self.auth_type == "bearer_token":
            self._access_token = self._creds["token"]
            return
        # OAuth types — refresh if expired
        if self._access_token and self._token_expires_at and datetime.utcnow() < self._token_expires_at:
            return
        if self.auth_type == "oauth_client_credentials":
            result = await fetch_oauth_token(
                self.instance_url, self._creds["client_id"], self._creds["client_secret"]
            )
        else:  # oauth_password
            result = await fetch_oauth_password_token(
                self.instance_url, self._creds["client_id"], self._creds["client_secret"],
                self._creds["username"], self._creds["password"]
            )
        self._access_token = result["access_token"]
        self._token_expires_at = result["expires_at"]

    def _auth_header(self) -> str:
        if self.auth_type == "basic":
            creds = base64.b64encode(
                f"{self._creds['username']}:{self._creds['password']}".encode()
            ).decode()
            return f"Basic {creds}"
        return f"Bearer {self._access_token}"

    async def get(self, table: str, params: dict | None = None) -> list[dict]:
        """Query a ServiceNow table. Returns list of records."""
        await self._ensure_token()
        url = f"{self.instance_url}/api/now/table/{table}"
        default_params = {"sysparm_limit": 1000, "sysparm_display_value": "false"}
        merged = {**default_params, **(params or {})}

        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.get(
                url, params=merged,
                headers={
                    "Authorization": self._auth_header(),
                    "Accept": "application/json",
                    "X-no-response-body": "false",
                },
            )
            response.raise_for_status()
            return response.json().get("result", [])

    async def get_stats(self, table: str, params: dict | None = None) -> dict:
        """Use aggregate API for counts — cheaper than fetching all records."""
        await self._ensure_token()
        url = f"{self.instance_url}/api/now/stats/{table}"
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.get(
                url, params=params or {},
                headers={"Authorization": self._auth_header(), "Accept": "application/json"},
            )
            response.raise_for_status()
            return response.json().get("result", {})
