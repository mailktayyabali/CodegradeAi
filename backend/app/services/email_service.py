import logging
import smtplib
import uuid
from datetime import timedelta
from email.message import EmailMessage
from html import escape
from typing import Any, Protocol

import redis
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.base import utcnow
from app.models.email_log import EmailLog
from app.models.enums import EmailStatus, EmailTemplateType
from app.services.settings_service import get_or_create_platform_settings

logger = logging.getLogger(__name__)

EMAIL_QUEUE_KEY = "codegrade:email_queue"


class EmailTransport(Protocol):
    """Protocol for pluggable SMTP or fake test email transports."""

    def send(
        self,
        *,
        recipient: str,
        subject: str,
        body_text: str,
        body_html: str,
        from_email: str,
        from_name: str,
        smtp_host: str,
        smtp_port: int,
        smtp_use_tls: bool,
        smtp_username: str,
        smtp_password: str,
    ) -> None: ...


class SmtpTransport:
    """Real SMTP transport sending emails via smtplib."""

    def send(
        self,
        *,
        recipient: str,
        subject: str,
        body_text: str,
        body_html: str,
        from_email: str,
        from_name: str,
        smtp_host: str,
        smtp_port: int,
        smtp_use_tls: bool,
        smtp_username: str,
        smtp_password: str,
    ) -> None:
        msg = EmailMessage()
        msg["Subject"] = subject
        msg["From"] = f"{from_name} <{from_email}>"
        msg["To"] = recipient
        msg.set_content(body_text)
        msg.add_alternative(body_html, subtype="html")

        with smtplib.SMTP(smtp_host, smtp_port, timeout=10) as client:
            if smtp_use_tls:
                client.starttls()
            if smtp_username:
                client.login(smtp_username, smtp_password)
            client.send_message(msg)


def render_email_template(
    template_type: EmailTemplateType, context: dict[str, Any]
) -> tuple[str, str, str]:
    """Render (subject, body_text, body_html) for a supported email template."""
    settings = get_settings()
    base_url = settings.app_base_url.rstrip("/")
    full_name = str(context.get("full_name") or "User")
    safe_name = escape(full_name)

    if template_type == EmailTemplateType.EMAIL_VERIFICATION:
        token = context.get("token", "")
        link = f"{base_url}/verify-email?token={token}"
        subject = "Verify your CodeGrade AI email address"
        body_text = (
            f"Hello {full_name},\n\n"
            f"Please verify your email address by visiting:\n{link}\n\n"
            "This link expires in 24 hours."
        )
        body_html = (
            f"<p>Hello {safe_name},</p>"
            f"<p>Please verify your email address by clicking "
            f'<a href="{escape(link)}">Verify Email</a>.</p>'
            f"<p>Link: <code>{escape(link)}</code></p>"
            "<p>This link expires in 24 hours.</p>"
        )
        return subject, body_text, body_html

    if template_type == EmailTemplateType.PASSWORD_RESET:
        token = context.get("token", "")
        link = f"{base_url}/reset-password?token={token}"
        subject = "Reset your CodeGrade AI password"
        body_text = (
            f"Hello {full_name},\n\n"
            f"We received a password reset request. Set a new password at:\n{link}\n\n"
            "This link expires in 1 hour. If you did not request this, you can ignore this email."
        )
        body_html = (
            f"<p>Hello {safe_name},</p>"
            f"<p>Reset your password using this link: "
            f'<a href="{escape(link)}">Reset Password</a>.</p>'
            "<p>This link expires in 1 hour.</p>"
        )
        return subject, body_text, body_html

    if template_type == EmailTemplateType.WELCOME_INVITE:
        token = context.get("token", "")
        role = str(context.get("role", "STUDENT"))
        if token:
            link = f"{base_url}/accept-invite?token={token}"
            action_text = f"Activate your {role} account and set your password here:\n{link}"
            action_html = (
                f"<p>Activate your {escape(role)} account and set your password: "
                f'<a href="{escape(link)}">Accept Invitation</a></p>'
            )
        else:
            link = f"{base_url}/login"
            action_text = f"Your {role} account has been created. Log in at:\n{link}"
            action_html = (
                f"<p>Your {escape(role)} account has been created. "
                f'<a href="{escape(link)}">Sign in</a>.</p>'
            )
        subject = "Welcome to CodeGrade AI"
        body_text = f"Hello {full_name},\n\n{action_text}\n"
        body_html = f"<p>Hello {safe_name},</p>{action_html}"
        return subject, body_text, body_html

    if template_type == EmailTemplateType.TEST_ASSIGNED:
        test_title = str(context.get("test_title", "Coding Assessment"))
        subject = f"Test Assigned: {test_title}"
        body_text = f"Hello {full_name},\n\nYou have been assigned to: {test_title}."
        body_html = f"<p>Hello {safe_name},</p><p>You have been assigned to: <b>{escape(test_title)}</b>.</p>"
        return subject, body_text, body_html

    if template_type == EmailTemplateType.SUBMISSION_RECEIVED:
        problem_title = str(context.get("problem_title", "Problem"))
        subject = f"Submission received for {problem_title}"
        body_text = f"Hello {full_name},\n\nYour submission for {problem_title} has been received."
        body_html = (
            f"<p>Hello {safe_name},</p>"
            f"<p>Your submission for <b>{escape(problem_title)}</b> has been received.</p>"
        )
        return subject, body_text, body_html

    test_title = str(context.get("test_title", "Coding Assessment"))
    subject = f"Results released: {test_title}"
    body_text = f"Hello {full_name},\n\nResults for {test_title} are now available."
    body_html = f"<p>Hello {safe_name},</p><p>Results for <b>{escape(test_title)}</b> are now available.</p>"
    return subject, body_text, body_html


def enqueue_email(
    db: Session,
    recipient_email: str,
    template_type: EmailTemplateType,
    context: dict[str, Any],
    redis_client: redis.Redis | None = None,
) -> EmailLog:
    """Create a queued EmailLog record and best-effort push its ID to Redis."""
    subject, body_text, body_html = render_email_template(template_type, context)
    log_row = EmailLog(
        recipient_email=recipient_email.lower().strip(),
        template_type=template_type,
        subject=subject,
        body_text=body_text,
        body_html=body_html,
        status=EmailStatus.QUEUED,
        attempt_count=0,
        max_attempts=3,
    )
    db.add(log_row)
    db.flush()

    if redis_client is not None:
        try:
            redis_client.lpush(EMAIL_QUEUE_KEY, str(log_row.id))
        except Exception as exc:
            logger.warning("Failed to push email job to Redis (will be swept from DB): %s", exc)

    return log_row


def process_email_job(
    db: Session,
    email_log_id: uuid.UUID,
    transport: EmailTransport | None = None,
) -> EmailLog:
    """Attempt delivery for an EmailLog row, handling retries and failure logging."""
    row = db.get(EmailLog, email_log_id)
    if row is None:
        raise ValueError(f"EmailLog {email_log_id} not found")

    if row.status == EmailStatus.SENT:
        return row

    env = get_settings()
    platform_cfg = get_or_create_platform_settings(db)
    active_transport = transport or SmtpTransport()

    row.attempt_count += 1
    try:
        active_transport.send(
            recipient=row.recipient_email,
            subject=row.subject,
            body_text=row.body_text,
            body_html=row.body_html,
            from_email=platform_cfg.smtp_from_email or env.smtp_from_email,
            from_name=platform_cfg.smtp_from_name or env.smtp_from_name,
            smtp_host=platform_cfg.smtp_host or env.smtp_host,
            smtp_port=platform_cfg.smtp_port or env.smtp_port,
            smtp_use_tls=platform_cfg.smtp_use_tls,
            smtp_username=env.smtp_username,
            smtp_password=env.smtp_password,
        )
        row.status = EmailStatus.SENT
        row.sent_at = utcnow()
        row.last_error = None
        row.next_retry_at = None
    except Exception as exc:
        row.status = EmailStatus.FAILED
        row.last_error = str(exc)[:1000]
        if row.attempt_count < row.max_attempts:
            backoff_seconds = 30 * (2 ** (row.attempt_count - 1))
            row.next_retry_at = utcnow() + timedelta(seconds=backoff_seconds)
        else:
            row.next_retry_at = None
        logger.error("Email delivery failed for %s (attempt %s): %s", row.id, row.attempt_count, exc)

    db.commit()
    db.refresh(row)
    return row
