"""Server-enforced password recovery & OTP verification service."""
import collections
import hashlib
import secrets
import threading
import time
import uuid
from datetime import datetime, timedelta, timezone
from typing import Optional

from sqlalchemy.orm import Session

from app.config import get_settings
from app.models.entities import PasswordResetOTP, User
from app.security.auth import hash_password, verify_password
from app.services.commerce import CommerceError
from app.services.email import (
    EmailDeliveryError,
    EmailNotConfiguredError,
    is_email_configured,
    missing_email_env_vars,
    send_password_reset_otp_email,
)

GENERIC_RESET_MESSAGE = (
    "If an account exists for this email address, a 6-digit verification code has been sent."
)

# Per-IP and per-email in-memory sliding window rate limiter (guards unregistered emails too)
_RL_LOCK = threading.Lock()
_IP_REQUESTS: dict[str, collections.deque[float]] = collections.defaultdict(collections.deque)
_EMAIL_REQUESTS: dict[str, collections.deque[float]] = collections.defaultdict(collections.deque)


def reset_rate_limiter_for_tests() -> None:
    """Clear in-memory rate-limit windows (used only by automated tests)."""
    with _RL_LOCK:
        _IP_REQUESTS.clear()
        _EMAIL_REQUESTS.clear()


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _as_utc(dt: Optional[datetime]) -> Optional[datetime]:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _sha256_hex(raw: str) -> str:
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _check_and_record_rate_limit(email_norm: str, client_ip: str) -> None:
    settings = get_settings()
    now_ts = time.time()
    hour_ago = now_ts - 3600.0
    cooldown = float(settings.otp_resend_cooldown_seconds)
    max_per_hour = int(settings.otp_max_requests_per_hour)

    with _RL_LOCK:
        email_q = _EMAIL_REQUESTS[email_norm]
        while email_q and email_q[0] < hour_ago:
            email_q.popleft()
        if email_q and (now_ts - email_q[-1]) < cooldown:
            wait_s = int(max(1, round(cooldown - (now_ts - email_q[-1]))))
            raise CommerceError(
                "OTP_COOLDOWN",
                f"Please wait {wait_s} seconds before requesting another verification code.",
                status_code=429,
            )
        if len(email_q) >= max_per_hour:
            raise CommerceError(
                "RATE_LIMITED",
                "Too many password reset requests for this email. Please try again later.",
                status_code=429,
            )

        ip_key = client_ip or "unknown"
        ip_q = _IP_REQUESTS[ip_key]
        while ip_q and ip_q[0] < hour_ago:
            ip_q.popleft()
        if len(ip_q) >= max_per_hour * 4:
            raise CommerceError(
                "RATE_LIMITED",
                "Too many password reset requests from your network. Please try again later.",
                status_code=429,
            )

        email_q.append(now_ts)
        ip_q.append(now_ts)


def _generate_otp() -> str:
    return f"{secrets.randbelow(900000) + 100000}"


def request_password_reset_otp(db: Session, email: str, client_ip: Optional[str] = None) -> dict:
    """
    Request a 6-digit password reset OTP.
    - Fails honestly with 503 if real email provider credentials are missing.
    - Enforces cooldown & hourly rate limits for both registered and unregistered emails.
    - Returns identical generic response for unregistered emails (prevents enumeration).
    - Invalidates prior active OTPs when resending.
    - Stores only a bcrypt hash of the OTP in the database.
    """
    settings = get_settings()
    if not is_email_configured():
        missing = ", ".join(missing_email_env_vars())
        raise CommerceError(
            "EMAIL_NOT_CONFIGURED",
            f"Password reset emails cannot be sent because email delivery is not configured. Missing: {missing}.",
            status_code=503,
        )

    email_norm = email.strip().lower()
    _check_and_record_rate_limit(email_norm, client_ip or "")

    expires_in = int(settings.otp_expire_minutes) * 60
    cooldown = int(settings.otp_resend_cooldown_seconds)

    user = (
        db.query(User)
        .filter(User.email == email_norm, User.is_active.is_(True), User.is_eval_user.is_(False))
        .first()
    )
    if not user:
        return {
            "message": GENERIC_RESET_MESSAGE,
            "expires_in_seconds": expires_in,
            "resend_cooldown_seconds": cooldown,
        }

    now = _utcnow()
    # DB-level hourly guard as defense in depth
    recent_count = (
        db.query(PasswordResetOTP)
        .filter(PasswordResetOTP.user_id == user.id, PasswordResetOTP.created_at >= now - timedelta(hours=1))
        .count()
    )
    if recent_count >= int(settings.otp_max_requests_per_hour):
        raise CommerceError(
            "RATE_LIMITED",
            "Too many password reset requests for this email. Please try again later.",
            status_code=429,
        )

    otp = _generate_otp()
    otp_record = PasswordResetOTP(
        id=str(uuid.uuid4()),
        user_id=user.id,
        otp_hash=hash_password(otp),
        expires_at=now + timedelta(minutes=int(settings.otp_expire_minutes)),
        attempt_count=0,
        max_attempts=int(settings.otp_max_attempts),
        request_ip=(client_ip or "")[:64] or None,
        created_at=now,
    )

    try:
        # Invalidate all previous unconsumed OTPs for this user
        db.query(PasswordResetOTP).filter(
            PasswordResetOTP.user_id == user.id,
            PasswordResetOTP.consumed_at.is_(None),
        ).update({"consumed_at": now}, synchronize_session=False)
        db.add(otp_record)
        db.flush()

        # Actually deliver email BEFORE committing so failed delivery never pretends to succeed
        send_password_reset_otp_email(
            to_email=user.email,
            full_name=user.full_name,
            otp=otp,
            expire_minutes=int(settings.otp_expire_minutes),
        )
        db.commit()
    except EmailNotConfiguredError as exc:
        db.rollback()
        raise CommerceError("EMAIL_NOT_CONFIGURED", str(exc), status_code=503) from exc
    except EmailDeliveryError as exc:
        db.rollback()
        raise CommerceError("EMAIL_DELIVERY_FAILED", str(exc), status_code=502) from exc
    except Exception:
        db.rollback()
        raise

    return {
        "message": GENERIC_RESET_MESSAGE,
        "expires_in_seconds": expires_in,
        "resend_cooldown_seconds": cooldown,
    }


def verify_reset_otp(db: Session, email: str, otp: str) -> dict:
    """
    Verify a 6-digit OTP and issue a single-use, short-lived reset authorization token.
    Enforces expiry, max attempts, and prevents reuse.
    """
    settings = get_settings()
    email_norm = email.strip().lower()
    now = _utcnow()

    user = (
        db.query(User)
        .filter(User.email == email_norm, User.is_active.is_(True), User.is_eval_user.is_(False))
        .first()
    )
    if not user:
        raise CommerceError(
            "INVALID_OTP",
            "Invalid or expired verification code.",
            status_code=400,
        )

    record = (
        db.query(PasswordResetOTP)
        .filter(
            PasswordResetOTP.user_id == user.id,
            PasswordResetOTP.consumed_at.is_(None),
            PasswordResetOTP.verified_at.is_(None),
        )
        .order_by(PasswordResetOTP.created_at.desc())
        .first()
    )
    if not record:
        raise CommerceError(
            "OTP_NOT_FOUND",
            "No active verification code found. Please request a new code.",
            status_code=400,
        )

    expires_at = _as_utc(record.expires_at)
    if expires_at is None or expires_at <= now:
        record.consumed_at = now
        db.commit()
        raise CommerceError(
            "OTP_EXPIRED",
            "This verification code has expired. Please request a new code.",
            status_code=400,
        )

    if record.attempt_count >= record.max_attempts:
        record.consumed_at = now
        db.commit()
        raise CommerceError(
            "OTP_MAX_ATTEMPTS",
            "Too many incorrect attempts. Please request a new verification code.",
            status_code=429,
        )

    record.attempt_count += 1
    if not verify_password(otp.strip(), record.otp_hash):
        remaining = max(0, record.max_attempts - record.attempt_count)
        if remaining == 0:
            record.consumed_at = now
            db.commit()
            raise CommerceError(
                "OTP_MAX_ATTEMPTS",
                "Too many incorrect attempts. Please request a new verification code.",
                status_code=429,
            )
        db.commit()
        raise CommerceError(
            "INVALID_OTP",
            f"Incorrect verification code. {remaining} attempt{'s' if remaining != 1 else ''} remaining.",
            status_code=400,
        )

    raw_reset_token = secrets.token_urlsafe(32)
    ttl_minutes = int(settings.reset_token_expire_minutes)
    record.verified_at = now
    record.reset_token_hash = _sha256_hex(raw_reset_token)
    record.reset_token_expires_at = now + timedelta(minutes=ttl_minutes)
    db.commit()

    return {
        "verified": True,
        "reset_token": raw_reset_token,
        "expires_in_seconds": ttl_minutes * 60,
        "message": "Email verified successfully. You may now set a new password.",
    }


def reset_password_with_token(
    db: Session,
    reset_token: str,
    new_password: str,
    confirm_password: str,
) -> dict:
    """
    Atomically verify the single-use reset authorization token, update password with bcrypt,
    consume all open OTP/reset tokens for the user, and bump token_version to invalidate
    all previously issued JWT sessions.
    """
    if new_password != confirm_password:
        raise CommerceError(
            "PASSWORD_MISMATCH",
            "New password and confirmation password do not match.",
            status_code=400,
        )

    token_hash = _sha256_hex(reset_token.strip())
    now = _utcnow()

    record = (
        db.query(PasswordResetOTP)
        .filter(PasswordResetOTP.reset_token_hash == token_hash)
        .first()
    )
    if not record or record.verified_at is None:
        raise CommerceError(
            "INVALID_RESET_TOKEN",
            "Invalid password reset authorization. Please verify your email again.",
            status_code=400,
        )

    if record.consumed_at is not None:
        raise CommerceError(
            "RESET_TOKEN_USED",
            "This password reset link has already been used. Please request a new code.",
            status_code=400,
        )

    token_exp = _as_utc(record.reset_token_expires_at)
    if token_exp is None or token_exp <= now:
        record.consumed_at = now
        db.commit()
        raise CommerceError(
            "RESET_TOKEN_EXPIRED",
            "Your password reset session has expired. Please request a new verification code.",
            status_code=400,
        )

    user = db.query(User).filter(User.id == record.user_id, User.is_active.is_(True)).first()
    if not user:
        record.consumed_at = now
        db.commit()
        raise CommerceError("USER_NOT_FOUND", "Account not found.", status_code=404)

    # Atomic update: hash password with bcrypt, bump token_version (invalidates all old JWTs),
    # and consume all open OTP / reset tokens for this user.
    user.password_hash = hash_password(new_password)
    user.token_version = int(getattr(user, "token_version", 0) or 0) + 1
    db.query(PasswordResetOTP).filter(
        PasswordResetOTP.user_id == user.id,
        PasswordResetOTP.consumed_at.is_(None),
    ).update({"consumed_at": now}, synchronize_session=False)
    db.commit()

    return {
        "message": "Your password has been updated successfully. You can now sign in using your new password."
    }
