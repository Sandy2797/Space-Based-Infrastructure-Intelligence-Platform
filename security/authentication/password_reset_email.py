"""SMTP delivery for password-reset links."""

import logging
import smtplib
import ssl
from email.message import EmailMessage
from urllib.parse import urlencode, urlsplit, urlunsplit

from security.config import SecuritySettings

logger = logging.getLogger("security.email")


def _build_reset_link(base_url: str, token: str) -> str:
    parts = urlsplit(base_url)
    if parts.scheme not in {"http", "https"} or not parts.netloc:
        raise ValueError("Password reset URL must be an absolute HTTP(S) URL.")
    query = parts.query
    token_parameter = urlencode({"token": token})
    query = f"{query}&{token_parameter}" if query else token_parameter
    return urlunsplit((parts.scheme, parts.netloc, parts.path, query, ""))


def send_password_reset_email(
    *,
    recipient: str,
    token: str,
    settings: SecuritySettings,
) -> bool:
    """Send a reset link; return False when delivery is not configured or fails.

    The raw token is included only in the recipient email and is never logged.
    """
    if not settings.smtp_host or not settings.smtp_from_email or not settings.password_reset_url:
        logger.warning("Password reset email is not configured.")
        return False

    try:
        reset_link = _build_reset_link(settings.password_reset_url, token)
        message = EmailMessage()
        message["Subject"] = "Reset your password"
        message["From"] = settings.smtp_from_email
        message["To"] = recipient
        message.set_content(
            "We received a request to reset your password.\n\n"
            f"Use this link within 30 minutes: {reset_link}\n\n"
            "If you did not request this change, you can ignore this email."
        )

        context = ssl.create_default_context()
        if settings.smtp_use_ssl:
            client = smtplib.SMTP_SSL(
                settings.smtp_host,
                settings.smtp_port,
                timeout=settings.smtp_timeout_seconds,
                context=context,
            )
        else:
            client = smtplib.SMTP(
                settings.smtp_host,
                settings.smtp_port,
                timeout=settings.smtp_timeout_seconds,
            )

        with client:
            client.ehlo()
            if settings.smtp_starttls and not settings.smtp_use_ssl:
                client.starttls(context=context)
                client.ehlo()
            if settings.smtp_username:
                client.login(
                    settings.smtp_username,
                    settings.smtp_password.get_secret_value()
                    if settings.smtp_password
                    else "",
                )
            client.send_message(message)
        return True
    except (OSError, smtplib.SMTPException, ValueError) as exc:
        logger.error("Password reset email delivery failed (%s).", type(exc).__name__)
        return False
