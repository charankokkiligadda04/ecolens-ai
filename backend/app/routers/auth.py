"""Auth routes: real Signup, Login & /me using salted PBKDF2 + stdlib HS256 JWT.

Zero extra heavy dependencies — runs smoothly on laptop & Render 512 MB free tier.
Uses MongoDB Atlas `users` collection (with automatic memory fallback for tests).
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
import time

from fastapi import APIRouter, Header, HTTPException

from app.config import normalize_language, settings
from app.db import db
from app.schemas import AuthResponse, LoginRequest, SignupRequest, UserInfo

router = APIRouter(prefix="/api/auth", tags=["Authentication"])

_TOKEN_TTL_SECONDS = 60 * 60 * 24 * 7  # 7 days


def _hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 120_000)
    return f"{salt}${dk.hex()}"


def _verify_password(password: str, stored: str) -> bool:
    try:
        salt, expected_hex = stored.split("$", 1)
    except ValueError:
        return False
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 120_000)
    return hmac.compare_digest(dk.hex(), expected_hex)


def _b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64url_decode(data: str) -> bytes:
    padding = "=" * (-len(data) % 4)
    return base64.urlsafe_b64decode(data + padding)


def _create_jwt(user_id: str, email: str, name: str) -> str:
    header = _b64url(json.dumps({"alg": "HS256", "typ": "JWT"}, separators=(",", ":")).encode())
    payload = _b64url(
        json.dumps(
            {
                "sub": user_id,
                "email": email,
                "name": name,
                "exp": int(time.time()) + _TOKEN_TTL_SECONDS,
            },
            separators=(",", ":"),
        ).encode()
    )
    signing_input = f"{header}.{payload}".encode("ascii")
    sig = hmac.new(settings.jwt_secret.encode("utf-8"), signing_input, hashlib.sha256).digest()
    return f"{header}.{payload}.{_b64url(sig)}"


def _decode_jwt(token: str) -> dict | None:
    try:
        parts = token.split(".")
        if len(parts) != 3:
            return None
        header, payload, sig = parts
        signing_input = f"{header}.{payload}".encode("ascii")
        expected = hmac.new(
            settings.jwt_secret.encode("utf-8"), signing_input, hashlib.sha256
        ).digest()
        if not hmac.compare_digest(_b64url(expected), sig):
            return None
        data = json.loads(_b64url_decode(payload).decode("utf-8"))
        if int(data.get("exp", 0)) < int(time.time()):
            return None
        return data
    except Exception:
        return None


def _to_user_info(doc: dict) -> UserInfo:
    return UserInfo(
        id=doc["id"],
        name=doc["name"],
        email=doc["email"],
        preferred_language=doc.get("preferred_language", "en"),
    )


@router.post("/signup", response_model=AuthResponse)
async def signup(payload: SignupRequest) -> AuthResponse:
    email = payload.email.strip().lower()
    if "@" not in email or "." not in email.split("@")[-1]:
        raise HTTPException(status_code=400, detail="Please enter a valid email address.")
    if db.get_user_by_email(email) is not None:
        raise HTTPException(status_code=409, detail="An account with this email already exists.")

    lang = normalize_language(payload.preferred_language)
    user_id = db.create_user(
        name=payload.name.strip(),
        email=email,
        password_hash=_hash_password(payload.password),
        preferred_language=lang,
    )
    token = _create_jwt(user_id=user_id, email=email, name=payload.name.strip())
    return AuthResponse(
        token=token,
        user=UserInfo(id=user_id, name=payload.name.strip(), email=email, preferred_language=lang),
    )


@router.post("/login", response_model=AuthResponse)
async def login(payload: LoginRequest) -> AuthResponse:
    email = payload.email.strip().lower()
    user = db.get_user_by_email(email)
    if user is None or not _verify_password(payload.password, user.get("password_hash", "")):
        raise HTTPException(status_code=401, detail="Invalid email or password.")

    token = _create_jwt(user_id=user["id"], email=user["email"], name=user["name"])
    return AuthResponse(token=token, user=_to_user_info(user))


@router.get("/me", response_model=UserInfo)
async def me(authorization: str | None = Header(default=None)) -> UserInfo:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail="Missing authentication token.")
    token = authorization.split(" ", 1)[1].strip()
    claims = _decode_jwt(token)
    if not claims or not claims.get("sub"):
        raise HTTPException(status_code=401, detail="Invalid or expired token.")
    user = db.get_user_by_id(claims["sub"])
    if user is None:
        raise HTTPException(status_code=401, detail="Account not found.")
    return _to_user_info(user)
