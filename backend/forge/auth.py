import os
import secrets
from functools import lru_cache
from uuid import UUID

import jwt
from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from .db import LOCAL, MODE

bearer = HTTPBearer(auto_error=False)
USERS = {
    "demo-a": UUID(int=0x40008000000000000001),
    "demo-b": UUID(int=0x40008000000000000002),
}


def service_secret():
    key = os.getenv("C_TOKEN", "demo-c") if LOCAL else os.environ.get("C_TOKEN", "")
    if not LOCAL and len(key) < 32:
        raise RuntimeError("C_TOKEN required")
    return key


@lru_cache
def keys(issuer):
    return jwt.PyJWKClient(issuer + "/.well-known/jwks.json", timeout=5)


def token(
    request: Request, cred: HTTPAuthorizationCredentials | None = Depends(bearer)
):
    if not cred or not cred.credentials.isascii() or len(cred.credentials) > 8192:
        raise HTTPException(401)
    if LOCAL:
        allowed = {"127.0.0.1", "localhost", "::1"}
        if MODE == "test":
            allowed.add("testclient")
        if (
            not request.client
            or request.client.host not in allowed
            or request.url.hostname not in allowed
        ):
            raise HTTPException(401)
    elif request.url.scheme != "https":
        raise HTTPException(401)
    return cred.credentials


def user(t=Depends(token)):
    if LOCAL:
        if t in USERS:
            return USERS[t]
        raise HTTPException(401)
    issuer = os.environ["SUPABASE_URL"].rstrip("/") + "/auth/v1"
    if not issuer.startswith("https://"):
        raise HTTPException(503)
    try:
        key = keys(issuer).get_signing_key_from_jwt(t)
        payload = jwt.decode(
            t,
            key.key,
            algorithms=["ES256", "RS256"],
            issuer=issuer,
            audience="authenticated",
            options={"require": ["exp", "iss", "aud", "sub"]},
        )
        return UUID(payload["sub"])
    except (jwt.PyJWTError, TypeError, ValueError, AttributeError):
        raise HTTPException(401) from None


def service(t=Depends(token)):
    if not secrets.compare_digest(t, service_secret()):
        raise HTTPException(401)
