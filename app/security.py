"""Partner API keys sent in the X-API-Key header.

Keys are random 32-byte tokens, so a plain SHA-256 is enough to store them safely (no salt or slow hash
needed, unlike passwords). Two scopes: `read` for partners, `write` for the team that maintains the data.
"""

import hashlib
import secrets
from collections.abc import Callable

from fastapi import Depends, Security
from fastapi.security import APIKeyHeader
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_session
from app.errors import ApiError
from app.models import ApiKey

_header = APIKeyHeader(name="X-API-Key", auto_error=False, description="Partner API key")

SCOPE_RANK = {"read": 1, "write": 2}


def hash_key(raw: str) -> str:
    return hashlib.sha256(raw.encode()).hexdigest()


def new_key() -> str:
    return "pd_" + secrets.token_urlsafe(32)


def require_scope(scope: str) -> Callable[..., ApiKey]:
    def dependency(raw: str | None = Security(_header), session: Session = Depends(get_session)) -> ApiKey:
        if not raw:
            raise ApiError(401, "unauthorized", "Missing X-API-Key header")
        key = session.scalar(select(ApiKey).where(ApiKey.key_hash == hash_key(raw)))
        if key is None or key.revoked:
            raise ApiError(401, "unauthorized", "Invalid or revoked API key")
        if SCOPE_RANK[key.scope] < SCOPE_RANK[scope]:
            raise ApiError(403, "forbidden", f"This key has '{key.scope}' scope; '{scope}' is required")
        return key

    return dependency
