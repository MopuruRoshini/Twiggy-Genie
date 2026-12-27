"""Automated security & end-to-end tests for Forgot Password & OTP Verification.

Uses the isolated SQLite test database from conftest.py and intercepts ONLY the
outbound email transport inside pytest so real external emails are not sent in CI.
"""
from datetime import datetime, timedelta, timezone

import pytest

from app.config import get_settings
from app.database.session import SessionLocal
from app.models.entities import PasswordResetOTP, User
from app.security.auth import verify_password
from app.services import email as email_service
from app.services import password_reset as reset_service


@pytest.fixture(autouse=True)
def reset_state(monkeypatch):
    reset_service.reset_rate_limiter_for_tests()
    monkeypatch.setenv("RESEND_API_KEY", "")
    monkeypatch.setenv("EMAIL_FROM", "")
    monkeypatch.setenv("SMTP_HOST", "")
    monkeypatch.setenv("OTP_RESEND_COOLDOWN_SECONDS", "60")
    monkeypatch.setenv("OTP_MAX_REQUESTS_PER_HOUR", "5")
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


def _enable_mock_resend(monkeypatch):
    sent = []
    monkeypatch.setenv("RESEND_API_KEY", "re_test_dummy_key_for_unit_tests")
    monkeypatch.setenv("EMAIL_FROM", "Twiggy Genie <noreply@example.com>")
    monkeypatch.setenv("APP_URL", "https://twiggy-genie.example.com")
    get_settings.cache_clear()

    def fake_send(to_email: str, full_name: str, otp: str, expire_minutes: int):
        sent.append({"to": to_email, "name": full_name, "otp": otp, "expire_minutes": expire_minutes})

    monkeypatch.setattr(reset_service, "send_password_reset_otp_email", fake_send)
    return sent


def _create_user(client, email: str, password: str = "OldPass@123"):
    r = client.post(
        "/api/auth/signup",
        json={
            "email": email,
            "password": password,
            "full_name": "Reset Tester",
            "city": "Bengaluru",
            "diet": "veg",
            "allergens": [],
        },
    )
    assert r.status_code == 201, r.text
    return r.json()["token"], r.json()["user"]


def test_missing_email_credentials_returns_503_honestly(client):
    r = client.post("/api/auth/forgot-password", json={"email": "anyone@example.com"})
    assert r.status_code == 503
    assert r.json()["detail"]["code"] == "EMAIL_NOT_CONFIGURED"


def test_unregistered_email_returns_identical_generic_response(client, monkeypatch):
    sent = _enable_mock_resend(monkeypatch)
    r = client.post("/api/auth/forgot-password", json={"email": "missing-user@example.com"})
    assert r.status_code == 200
    body = r.json()
    assert body["message"] == reset_service.GENERIC_RESET_MESSAGE
    assert body["expires_in_seconds"] == 300
    assert sent == []  # Never sends email for unknown address


def test_email_template_contains_branding_otp_expiry_and_warning():
    subject, text_body, html_body = email_service.build_otp_email_content(
        "Roshini", "482913", 5, "https://twiggy-genie.example.com"
    )
    assert "Twiggy Genie" in subject
    assert "482913" in text_body
    assert "5 minutes" in text_body
    assert "ignore this email" in text_body.lower()
    assert "4 8 2 9 1 3" in html_body
    assert "Twiggy" in html_body and "Genie" in html_body


def test_full_password_reset_flow_and_session_invalidation(client, monkeypatch):
    sent = _enable_mock_resend(monkeypatch)
    old_token, user = _create_user(client, "flow-user@example.com", "OldPass@123")

    # 1. Request OTP
    r1 = client.post("/api/auth/forgot-password", json={"email": "flow-user@example.com"})
    assert r1.status_code == 200
    assert len(sent) == 1
    otp = sent[0]["otp"]
    assert len(otp) == 6 and otp.isdigit()
    # OTP must NEVER appear in API response
    assert otp not in r1.text

    # 2. Verify OTP is stored ONLY as a hash (never plaintext)
    with SessionLocal() as db:
        rec = db.query(PasswordResetOTP).filter(PasswordResetOTP.user_id == user["id"]).first()
        assert rec is not None
        assert rec.otp_hash != otp
        assert verify_password(otp, rec.otp_hash)
        assert rec.verified_at is None
        assert rec.consumed_at is None

    # 3. Verify OTP
    r2 = client.post("/api/auth/verify-reset-otp", json={"email": "flow-user@example.com", "otp": otp})
    assert r2.status_code == 200, r2.text
    reset_token = r2.json()["reset_token"]
    assert r2.json()["verified"] is True

    # 4. OTP cannot be reused
    r_reuse = client.post("/api/auth/verify-reset-otp", json={"email": "flow-user@example.com", "otp": otp})
    assert r_reuse.status_code == 400

    # 5. Weak password & mismatch rejected
    r_weak = client.post(
        "/api/auth/reset-password",
        json={"reset_token": reset_token, "new_password": "weakpassword", "confirm_password": "weakpassword"},
    )
    assert r_weak.status_code == 422

    r_mismatch = client.post(
        "/api/auth/reset-password",
        json={"reset_token": reset_token, "new_password": "NewStrong@123", "confirm_password": "Different@123"},
    )
    assert r_mismatch.status_code == 400
    assert r_mismatch.json()["detail"]["code"] == "PASSWORD_MISMATCH"

    # 6. Successful reset
    r3 = client.post(
        "/api/auth/reset-password",
        json={"reset_token": reset_token, "new_password": "NewStrong@123", "confirm_password": "NewStrong@123"},
    )
    assert r3.status_code == 200, r3.text

    # 7. Replay of reset token rejected
    r_replay = client.post(
        "/api/auth/reset-password",
        json={"reset_token": reset_token, "new_password": "Another@123", "confirm_password": "Another@123"},
    )
    assert r_replay.status_code == 400
    assert r_replay.json()["detail"]["code"] == "RESET_TOKEN_USED"

    # 8. Old password no longer works
    r_old_login = client.post("/api/auth/login", json={"email": "flow-user@example.com", "password": "OldPass@123"})
    assert r_old_login.status_code == 401

    # 9. Pre-reset JWT session is immediately invalidated
    r_old_me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {old_token}"})
    assert r_old_me.status_code == 401

    # 10. New password works immediately and returns fresh valid JWT
    r_new_login = client.post("/api/auth/login", json={"email": "flow-user@example.com", "password": "NewStrong@123"})
    assert r_new_login.status_code == 200
    new_token = r_new_login.json()["token"]
    r_new_me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {new_token}"})
    assert r_new_me.status_code == 200


def test_incorrect_otp_attempts_and_lockout(client, monkeypatch):
    sent = _enable_mock_resend(monkeypatch)
    _create_user(client, "lockout@example.com")

    assert client.post("/api/auth/forgot-password", json={"email": "lockout@example.com"}).status_code == 200
    correct_otp = sent[0]["otp"]
    wrong_otp = "000000" if correct_otp != "000000" else "999999"

    for i in range(4):
        r = client.post("/api/auth/verify-reset-otp", json={"email": "lockout@example.com", "otp": wrong_otp})
        assert r.status_code == 400
        assert r.json()["detail"]["code"] == "INVALID_OTP"

    # 5th wrong attempt locks & consumes the OTP
    r_lock = client.post("/api/auth/verify-reset-otp", json={"email": "lockout@example.com", "otp": wrong_otp})
    assert r_lock.status_code == 429
    assert r_lock.json()["detail"]["code"] == "OTP_MAX_ATTEMPTS"

    # Even the correct OTP is now rejected
    r_after = client.post("/api/auth/verify-reset-otp", json={"email": "lockout@example.com", "otp": correct_otp})
    assert r_after.status_code == 400


def test_expired_otp_rejected(client, monkeypatch):
    sent = _enable_mock_resend(monkeypatch)
    _, user = _create_user(client, "expired@example.com")
    assert client.post("/api/auth/forgot-password", json={"email": "expired@example.com"}).status_code == 200
    otp = sent[0]["otp"]

    with SessionLocal() as db:
        rec = db.query(PasswordResetOTP).filter(PasswordResetOTP.user_id == user["id"]).first()
        rec.expires_at = datetime.now(timezone.utc) - timedelta(seconds=10)
        db.commit()

    r = client.post("/api/auth/verify-reset-otp", json={"email": "expired@example.com", "otp": otp})
    assert r.status_code == 400
    assert r.json()["detail"]["code"] == "OTP_EXPIRED"


def test_resend_invalidates_previous_otp_and_enforces_cooldown(client, monkeypatch):
    sent = _enable_mock_resend(monkeypatch)
    _create_user(client, "resend@example.com")

    assert client.post("/api/auth/forgot-password", json={"email": "resend@example.com"}).status_code == 200
    first_otp = sent[0]["otp"]

    # Immediate resend blocked by 60s cooldown
    r_fast = client.post("/api/auth/forgot-password", json={"email": "resend@example.com"})
    assert r_fast.status_code == 429
    assert r_fast.json()["detail"]["code"] == "OTP_COOLDOWN"

    # Allow cooldown to pass cleanly for test
    reset_service.reset_rate_limiter_for_tests()
    assert client.post("/api/auth/forgot-password", json={"email": "resend@example.com"}).status_code == 200
    second_otp = sent[1]["otp"]

    if first_otp != second_otp:
        r_old = client.post("/api/auth/verify-reset-otp", json={"email": "resend@example.com", "otp": first_otp})
        assert r_old.status_code == 400

    r_new = client.post("/api/auth/verify-reset-otp", json={"email": "resend@example.com", "otp": second_otp})
    assert r_new.status_code == 200
    assert r_new.json()["verified"] is True
