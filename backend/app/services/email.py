"""Transactional email delivery for Twiggy Genie (Resend HTTPS API or SMTP).

Strict policy:
  - Never simulates email delivery or fakes success.
  - Never logs or prints OTP codes or API credentials.
  - Raises EmailNotConfiguredError when no real provider credentials are set.
"""
import html
import logging
import smtplib
import ssl
from email.message import EmailMessage

import httpx

from app.config import get_settings

logger = logging.getLogger(__name__)


class EmailNotConfiguredError(Exception):
    """Raised when neither Resend nor SMTP credentials are configured."""


class EmailDeliveryError(Exception):
    """Raised when the configured email provider fails to send a message."""


def is_email_configured() -> bool:
    settings = get_settings()
    has_from = bool(settings.email_from and settings.email_from.strip())
    has_resend = bool(settings.resend_api_key and settings.resend_api_key.strip())
    has_smtp = bool(settings.smtp_host and settings.smtp_host.strip())
    return has_from and (has_resend or has_smtp)


def missing_email_env_vars() -> list[str]:
    settings = get_settings()
    missing: list[str] = []
    if not (settings.email_from and settings.email_from.strip()):
        missing.append("EMAIL_FROM")
    has_resend = bool(settings.resend_api_key and settings.resend_api_key.strip())
    has_smtp = bool(settings.smtp_host and settings.smtp_host.strip())
    if not has_resend and not has_smtp:
        missing.append("RESEND_API_KEY (or SMTP_HOST/SMTP_USERNAME/SMTP_PASSWORD)")
    return missing


def build_otp_email_content(full_name: str, otp: str, expire_minutes: int, app_url: str) -> tuple[str, str, str]:
    """Return (subject, plain_text, html_body) for the branded Twiggy Genie OTP email."""
    safe_name = html.escape(full_name.strip() or "there")
    safe_url = html.escape((app_url or "http://localhost:5173").rstrip("/"))
    spaced_otp = " ".join(otp)

    subject = "Your Twiggy Genie Password Reset Code"
    text_body = (
        f"Hi {full_name.strip() or 'there'},\n\n"
        f"Use this 6-digit verification code to reset your Twiggy Genie password:\n\n"
        f"    {otp}\n\n"
        f"This code will expire in {expire_minutes} minutes.\n\n"
        f"If you did not request this password reset, you can safely ignore this email. "
        f"Your password will remain unchanged.\n\n"
        f"— Twiggy Genie\n"
        f"{(app_url or 'http://localhost:5173').rstrip('/')}\n"
    )

    html_body = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{subject}</title>
</head>
<body style="margin:0;padding:0;background-color:#FFF9F0;font-family:Inter,-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;color:#171D1A;">
  <table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="background-color:#FFF9F0;padding:32px 16px;">
    <tr>
      <td align="center">
        <table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="max-width:520px;background-color:#FFFFFF;border-radius:24px;overflow:hidden;border:1px solid rgba(6,75,61,0.12);box-shadow:0 8px 24px rgba(6,75,61,0.06);">
          <tr>
            <td style="background-color:#064B3D;padding:24px 32px;text-align:center;">
              <table role="presentation" cellspacing="0" cellpadding="0" style="margin:0 auto;">
                <tr>
                  <td style="width:40px;height:40px;background-color:#073D32;border:1px solid rgba(255,255,255,0.16);border-radius:12px;text-align:center;vertical-align:middle;">
                    <svg width="24" height="24" viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg" style="display:block;margin:0 auto;">
                      <path d="M5 17C5 12 9 7.5 16.5 6.5C14.8 9.2 13.8 11.4 13.6 13.2C16.2 12.6 18 12.1 19 11.5C17.2 15.8 13 18.2 7.5 18.5C6.2 18.6 5 18 5 17Z" fill="#FFFFFF"/>
                      <path d="M17.5 3L18.2 5L20.2 5.7L18.2 6.4L17.5 8.4L16.8 6.4L14.8 5.7L16.8 5L17.5 3Z" fill="#FF922E"/>
                    </svg>
                  </td>
                  <td style="padding-left:12px;font-size:20px;font-weight:800;color:#FFFFFF;letter-spacing:-0.02em;">
                    Twiggy <span style="color:#FF922E;">Genie</span>
                  </td>
                </tr>
              </table>
            </td>
          </tr>
          <tr>
            <td style="padding:32px;">
              <h1 style="margin:0 0 12px;font-size:22px;font-weight:800;color:#171D1A;">Reset Your Password</h1>
              <p style="margin:0 0 20px;font-size:14px;line-height:1.6;color:#44524B;">
                Hi {safe_name}, we received a request to reset the password for your Twiggy Genie account.
                Enter the verification code below to continue:
              </p>
              <div style="background-color:#FFF9F0;border:2px dashed #15966B;border-radius:16px;padding:20px;text-align:center;margin:24px 0;">
                <div style="font-size:11px;font-weight:700;letter-spacing:0.12em;text-transform:uppercase;color:#064B3D;margin-bottom:8px;">
                  Verification Code
                </div>
                <div style="font-size:34px;font-weight:800;letter-spacing:0.22em;color:#064B3D;font-family:'SFMono-Regular',Consolas,'Liberation Mono',Menlo,monospace;">
                  {spaced_otp}
                </div>
              </div>
              <p style="margin:0 0 16px;font-size:13px;line-height:1.6;color:#44524B;text-align:center;">
                This code expires in <strong>{expire_minutes} minutes</strong> and can only be used once.
              </p>
              <div style="background-color:#F8FAF9;border-left:4px solid #FF922E;border-radius:8px;padding:12px 16px;margin-top:24px;">
                <p style="margin:0;font-size:12px;line-height:1.5;color:#44524B;">
                  <strong>Security notice:</strong> If you did not request this password reset, ignore this email.
                  Your account password will not change. Never share this code with anyone.
                </p>
              </div>
            </td>
          </tr>
          <tr>
            <td style="padding:18px 32px;background-color:#F8FAF9;border-top:1px solid rgba(6,75,61,0.08);text-align:center;font-size:12px;color:#627069;">
              Sent by <a href="{safe_url}" style="color:#064B3D;font-weight:700;text-decoration:none;">Twiggy Genie</a> — India&apos;s First AI Food Ordering Assistant
            </td>
          </tr>
        </table>
      </td>
    </tr>
  </table>
</body>
</html>"""
    return subject, text_body, html_body


def _send_via_resend(to_email: str, subject: str, text_body: str, html_body: str) -> None:
    settings = get_settings()
    try:
        resp = httpx.post(
            "https://api.resend.com/emails",
            headers={
                "Authorization": f"Bearer {settings.resend_api_key.strip()}",
                "Content-Type": "application/json",
            },
            json={
                "from": settings.email_from.strip(),
                "to": [to_email],
                "subject": subject,
                "text": text_body,
                "html": html_body,
            },
            timeout=15.0,
        )
    except httpx.HTTPError as exc:
        logger.error("Resend transport error while sending OTP email: %s", type(exc).__name__)
        raise EmailDeliveryError("Could not reach the email delivery service. Please try again shortly.") from exc

    if resp.status_code >= 400:
        logger.error("Resend API rejected OTP email with status %s", resp.status_code)
        raise EmailDeliveryError("Email delivery provider rejected the message. Please verify EMAIL_FROM and RESEND_API_KEY.")


def _send_via_smtp(to_email: str, subject: str, text_body: str, html_body: str) -> None:
    settings = get_settings()
    msg = EmailMessage()
    msg["From"] = settings.email_from.strip()
    msg["To"] = to_email
    msg["Subject"] = subject
    msg.set_content(text_body)
    msg.add_alternative(html_body, subtype="html")

    try:
        host = settings.smtp_host.strip()
        port = int(settings.smtp_port or 587)
        if port == 465:
            context = ssl.create_default_context()
            with smtplib.SMTP_SSL(host, port, context=context, timeout=15) as server:
                if settings.smtp_username:
                    server.login(settings.smtp_username, settings.smtp_password)
                server.send_message(msg)
        else:
            with smtplib.SMTP(host, port, timeout=15) as server:
                server.ehlo()
                if settings.smtp_use_tls:
                    server.starttls(context=ssl.create_default_context())
                    server.ehlo()
                if settings.smtp_username:
                    server.login(settings.smtp_username, settings.smtp_password)
                server.send_message(msg)
    except Exception as exc:
        logger.error("SMTP error while sending OTP email: %s", type(exc).__name__)
        raise EmailDeliveryError("Could not send verification email via SMTP. Please verify SMTP configuration.") from exc


def send_password_reset_otp_email(to_email: str, full_name: str, otp: str, expire_minutes: int) -> None:
    """Send a real OTP email via Resend API or SMTP. Never fakes delivery or logs the OTP."""
    if not is_email_configured():
        missing = ", ".join(missing_email_env_vars())
        raise EmailNotConfiguredError(
            f"Email delivery is not configured on the server. Missing environment variables: {missing}."
        )
    settings = get_settings()
    subject, text_body, html_body = build_otp_email_content(full_name, otp, expire_minutes, settings.app_url)
    if settings.resend_api_key and settings.resend_api_key.strip():
        _send_via_resend(to_email, subject, text_body, html_body)
    else:
        _send_via_smtp(to_email, subject, text_body, html_body)
