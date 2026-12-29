"""Auth routes & reusable JWT dependency for strict per-user data isolation.

Security features:
- Salted PBKDF2-SHA256 password hashing (120k iterations).
- HS256 JWTs with iat, jti, exp, and token_version (`tv`) claims.
- Token revocation: password change or logout-all bumps token_version.
- Login throttling per account and constant-work verification for unknown emails.
- Password recovery with single-use, hashed, expiring reset tokens.
- Password policy enforced on signup, change, and reset.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import logging
import secrets
import time
import uuid
from datetime import timedelta

from fastapi import APIRouter, Depends, Header, HTTPException, Request

from app.config import normalize_language, settings
from app.db import DuplicateUserError, db, utcnow
from app.schemas import (
    AuthResponse,
    ChangePasswordRequest,
    ForgotPasswordRequest,
    LoginRequest,
    ResetPasswordRequest,
    SignupRequest,
    UserInfo,
)
from app.security import login_throttle, validate_password
from app.services.email_service import send_password_reset_email

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/auth", tags=["Authentication"])

_TOKEN_TTL_SECONDS = 60 * 60 * 24 * 7  # 7 days


def _hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 120_000)
    return f"{salt}${dk.hex()}"


def _verify_password(password: str, stored: str) -> bool:
    try:
        salt, expected_hex = stored.split("$", 1)
    except (ValueError, AttributeError):
        return False
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 120_000)
    return hmac.compare_digest(dk.hex(), expected_hex)


# Pre-computed hash used to keep login timing similar for unknown emails.
_DUMMY_HASH = _hash_password(secrets.token_hex(16))


def _b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64url_decode(data: str) -> bytes:
    padding = "=" * (-len(data) % 4)
    return base64.urlsafe_b64decode(data + padding)


def _create_jwt(user_id: str, email: str, name: str, token_version: int = 0) -> str:
    now = int(time.time())
    header = _b64url(json.dumps({"alg": "HS256", "typ": "JWT"}, separators=(",", ":")).encode())
    payload = _b64url(
        json.dumps(
            {
                "sub": user_id,
                "email": email,
                "name": name,
                "iat": now,
                "jti": uuid.uuid4().hex,
                "tv": int(token_version),
                "exp": now + _TOKEN_TTL_SECONDS,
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
        try:
            header_data = json.loads(_b64url_decode(header).decode("utf-8"))
        except Exception:
            return None
        if header_data.get("alg") != "HS256" or header_data.get("typ") != "JWT":
            return None
        signing_input = f"{header}.{payload}".encode("ascii")
        expected = hmac.new(
            settings.jwt_secret.encode("utf-8"), signing_input, hashlib.sha256
        ).digest()
        if not hmac.compare_digest(_b64url(expected), sig):
            return None
        data = json.loads(_b64url_decode(payload).decode("utf-8"))
        now = int(time.time())
        if int(data.get("exp", 0)) < now:
            return None
        if int(data.get("iat", 0)) > now + 60:
            return None
        if not data.get("sub") or not data.get("jti"):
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


def _issue_token(user: dict) -> str:
    return _create_jwt(
        user_id=user["id"],
        email=user["email"],
        name=user["name"],
        token_version=int(user.get("token_version", 0) or 0),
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
    token_version = int(user.get("token_version", 0) or 0)
    if int(claims.get("tv", 0)) != token_version:
        raise HTTPException(
            status_code=401,
            detail="Your session is no longer valid. Please sign in again.",
        )
    return user


def user_scope_id(user: dict) -> str:
    """Canonical DB partition key tied strictly to the authenticated account."""
    return f"user-{user['id']}"


@router.post("/signup", response_model=AuthResponse)
def signup(payload: SignupRequest) -> AuthResponse:
    email = payload.email.strip().lower()
    if "@" not in email or "." not in email.split("@")[-1]:
        raise HTTPException(status_code=400, detail="Please enter a valid email address.")
    weak = validate_password(payload.password)
    if weak:
        raise HTTPException(status_code=400, detail=weak)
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
        from app.metrics import increment_total_users

        increment_total_users()
    except Exception:
        pass
    user_doc = {"id": user_id, "name": payload.name.strip(), "email": email, "token_version": 0}
    token = _issue_token(user_doc)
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
    if user is None:
        # Verify against a dummy hash so timing does not reveal whether an account exists.
        _verify_password(payload.password, _DUMMY_HASH)
        login_throttle.record_failure(email)
        raise HTTPException(status_code=401, detail="Invalid email or password.")
    if not _verify_password(payload.password, user.get("password_hash", "")):
        login_throttle.record_failure(email)
        raise HTTPException(status_code=401, detail="Invalid email or password.")

    login_throttle.reset(email)
    token = _issue_token(user)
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
    weak = validate_password(payload.new_password)
    if weak:
        raise HTTPException(status_code=400, detail=weak)
    db.update_user_password(user["id"], _hash_password(payload.new_password))
    refreshed = db.get_user_by_id(user["id"]) or user
    # Return a fresh token so the current device stays signed in while older tokens are revoked.
    return {"ok": True, "detail": "Password updated.", "token": _issue_token(refreshed)}


@router.post("/logout-all")
def logout_all(user: dict = Depends(require_user)) -> dict:
    """Revoke every issued token for this account."""
    db.bump_token_version(user["id"])
    return {"ok": True, "detail": "All sessions signed out."}


@router.post("/forgot-password")
def forgot_password(payload: ForgotPasswordRequest, request: Request) -> dict:
    """Request a password reset. Always returns success to avoid account enumeration."""
    email = payload.email.strip().lower()
    generic = {"ok": True, "detail": "If that email exists, a reset link has been sent."}
    user = db.get_user_by_email(email)
    if user is None:
        return generic
    raw_token = secrets.token_urlsafe(32)
    token_hash = hashlib.sha256(raw_token.encode("utf-8")).hexdigest()
    expires_at = utcnow() + timedelta(minutes=settings.password_reset_ttl_minutes)
    db.delete_password_resets_for_user(user["id"])
    db.create_password_reset(user["id"], email, token_hash, expires_at)
    origin = (str(request.headers.get("origin") or "")).strip().rstrip("/")
    if not origin or origin not in settings.cors_origins:
        origin = settings.cors_origins[0] if settings.cors_origins else ""
    reset_link = f"{origin}/?reset_token={raw_token}" if origin else f"?reset_token={raw_token}"
    sent = send_password_reset_email(email, user.get("name", ""), reset_link)
    if settings.allow_dev_reset_token and not settings.is_production:
        # Local development helper only; never enabled in production.
        return {**generic, "dev_reset_token": raw_token, "email_sent": sent}
    return {**generic, "email_sent": sent}


@router.post("/reset-password")
def reset_password(payload: ResetPasswordRequest) -> dict:
    weak = validate_password(payload.new_password)
    if weak:
        raise HTTPException(status_code=400, detail=weak)
    token_hash = hashlib.sha256(payload.token.encode("utf-8")).hexdigest()
    record = db.consume_password_reset(token_hash)
    if record is None:
        raise HTTPException(
            status_code=400, detail="This reset link is invalid or has expired. Please request a new one."
        )
    user = db.get_user_by_id(record.get("user_id", ""))
    if user is None:
        raise HTTPException(status_code=400, detail="Account not found. Please sign up again.")
    db.update_user_password(user["id"], _hash_password(payload.new_password))
    db.delete_password_resets_for_user(user["id"])
    return {"ok": True, "detail": "Password reset. You can now sign in."}


@router.get("/me", response_model=UserInfo)
def me(authorization: str | None = Header(default=None)) -> UserInfo:
    user = require_user(authorization)
    return _to_user_info(user)
