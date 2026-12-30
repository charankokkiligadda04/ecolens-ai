"""Optional SMTP email delivery for password recovery.

Set SMTP_HOST, SMTP_PORT, SMTP_USERNAME, SMTP_PASSWORD and SMTP_FROM to enable
real delivery. Without SMTP the reset link is only logged (never printed with
the token in production) and the API stays silent about account existence.
"""

from __future__ import annotations

import logging
import smtplib
import ssl
from email.message import EmailMessage

from app.config import settings

logger = logging.getLogger(__name__)


def send_password_reset_email(to_email: str, name: str, reset_link: str) -> bool:
    """Send a reset email. Returns True when SMTP accepted the message."""
    if not settings.smtp_configured:
        logger.info("SMTP not configured; password reset email was not sent.")
        return False
    try:
        msg = EmailMessage()
        msg["Subject"] = "Reset your EcoLens AI password"
        msg["From"] = settings.smtp_from
        msg["To"] = to_email
        msg.set_content(
            f"Hello {name or 'there'},\n\n"
            "We received a request to reset your EcoLens AI password.\n"
            f"Open this link within {settings.password_reset_ttl_minutes} minutes:\n"
            f"{reset_link}\n\n"
            "If you did not ask for this, you can ignore this email.\n"
        )
        port = settings.smtp_port
        host = settings.smtp_host
        if port == 465:
            with smtplib.SMTP_SSL(host, port, timeout=10, context=ssl.create_default_context()) as server:
                if settings.smtp_username:
                    server.login(settings.smtp_username, settings.smtp_password)
                server.send_message(msg)
        else:
            with smtplib.SMTP(host, port, timeout=10) as server:
                server.ehlo()
                try:
                    server.starttls(context=ssl.create_default_context())
                    server.ehlo()
                except smtplib.SMTPException:
                    pass
                if settings.smtp_username:
                    server.login(settings.smtp_username, settings.smtp_password)
                server.send_message(msg)
        return True
    except Exception as exc:
        logger.warning("Password reset email failed: %s", type(exc).__name__)
        return False
