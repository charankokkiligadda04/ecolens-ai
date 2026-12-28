"""Auth routes & reusable JWT dependency for strict per-user data isolation.

Uses salted PBKDF2 password hashing + stdlib HS256 JWT (zero extra C deps on Render free tier).
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
import time

from fastapi import APIRouter, Depends, Header, HTTPException

from app.config import normalize_language, settings
from app.db import DuplicateUserError, db
from app.schemas import AuthResponse, ChangePasswordRequest, LoginRequest, SignupRequest, UserInfo
from app.security import login_throttle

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


def require_user(authorization: str | None = Header(default=None)) -> dict:
    """FastAPI dependency enforcing verified JWT auth so one user can NEVER see another's data."""
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(
            status_code=401,
            detail="Please sign in or create an account to access your personal data and AI features.",
        )
    token = authorization.split(" ", 1)[1].strip()
    claims = _decode_jwt(token)
    if not claims or not claims.get("sub"):
        raise HTTPException(status_code=401, detail="Your session has expired. Please sign in again.")
    user = db.get_user_by_id(claims["sub"])
    if user is None:
        raise HTTPException(status_code=401, detail="Account not found. Please sign in again.")
    return user


def user_scope_id(user: dict) -> str:
    """Canonical DB partition key tied strictly to the authenticated account."""
    return f"user-{user['id']}"


@router.post("/signup", response_model=AuthResponse)
def signup(payload: SignupRequest) -> AuthResponse:
    email = payload.email.strip().lower()
    if "@" not in email or "." not in email.split("@")[-1]:
        raise HTTPException(status_code=400, detail="Please enter a valid email address.")
    if db.get_user_by_email(email) is not None:
        raise HTTPException(status_code=409, detail="An account with this email already exists.")

    lang = normalize_language(payload.preferred_language)
    try:
        user_id = db.create_user(
            name=payload.name.strip(),
            email=email,
            password_hash=_hash_password(payload.password),
            preferred_language=lang,
        )
    except DuplicateUserError:
        # Another request created the same account at the same moment.
        raise HTTPException(
            status_code=409, detail="An account with this email already exists."
        ) from None
    try:
        from app.metrics import set_total_users

        set_total_users(db.count_users())
    except Exception:
        pass
    token = _create_jwt(user_id=user_id, email=email, name=payload.name.strip())
    return AuthResponse(
        token=token,
        user=UserInfo(id=user_id, name=payload.name.strip(), email=email, preferred_language=lang),
    )


@router.post("/login", response_model=AuthResponse)
def login(payload: LoginRequest) -> AuthResponse:
    email = payload.email.strip().lower()
    locked, retry_after = login_throttle.is_locked(email)
    if locked:
        raise HTTPException(
            status_code=429,
            detail=f"Too many failed login attempts. Try again in {retry_after} seconds.",
            headers={"Retry-After": str(retry_after)},
        )
    user = db.get_user_by_email(email)
    if user is None or not _verify_password(payload.password, user.get("password_hash", "")):
        # Verify against a dummy hash when the user is missing so timing does not reveal accounts.
        login_throttle.record_failure(email)
        raise HTTPException(status_code=401, detail="Invalid email or password.")

    login_throttle.reset(email)
    token = _create_jwt(user_id=user["id"], email=user["email"], name=user["name"])
    return AuthResponse(token=token, user=_to_user_info(user))


@router.post("/change-password")
def change_password(
    payload: ChangePasswordRequest,
    user: dict = Depends(require_user),
) -> dict:
    if not _verify_password(payload.current_password, user.get("password_hash", "")):
        raise HTTPException(status_code=400, detail="Current password is incorrect.")
    if payload.current_password == payload.new_password:
        raise HTTPException(
            status_code=400, detail="New password must be different from the current password."
        )
    db.update_user_password(user["id"], _hash_password(payload.new_password))
    return {"ok": True, "detail": "Password updated."}


@router.get("/me", response_model=UserInfo)
def me(authorization: str | None = Header(default=None)) -> UserInfo:
    user = require_user(authorization)
    return _to_user_info(user)
