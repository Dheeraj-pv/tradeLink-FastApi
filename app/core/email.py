import logging
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

import aiosmtplib

from .config import settings

logger = logging.getLogger(__name__)


async def send_email(
    to_email: str,
    subject: str,
    html_content: str,
    text_content: str = None,
) -> bool:
    """Send an email using SMTP."""
    try:
        msg = MIMEMultipart("alternative")
        msg["From"] = settings.SMTP_FROM
        msg["To"] = to_email
        msg["Subject"] = subject

        # Plain text fallback
        if not text_content:
            text_content = html_content.replace("<", "&lt;").replace(">", "&gt;")
        part1 = MIMEText(text_content, "plain")
        part2 = MIMEText(html_content, "html")
        msg.attach(part1)
        msg.attach(part2)

        await aiosmtplib.send(
            msg,
            hostname=settings.SMTP_HOST,
            port=settings.SMTP_PORT,
            use_tls=settings.SMTP_SECURE,
            username=settings.SMTP_USER if settings.SMTP_USER else None,
            password=settings.SMTP_PASS if settings.SMTP_PASS else None,
        )
        logger.info(f"Email sent to {to_email}")
        return True
    except Exception as e:
        logger.error(f"Failed to send email to {to_email}: {e}")
        return False


async def send_password_reset_email(to_email: str, reset_url: str) -> bool:
    subject = "Reset Your Password - TradeLink"
    html = f"""
    <html>
        <body style="font-family: Arial, sans-serif; max-width: 600px;
                     margin: 0 auto; padding: 20px;">
            <h2 style="color: #1a2540;">Reset Your Password</h2>
            <p>You requested to reset your password for your TradeLink account.</p>
            <p>Click the button below to reset your password:</p>
            <div style="text-align: center; margin: 30px 0;">
                <a href="{reset_url}"
                   style="background-color: #1a2540; color: white;
                          padding: 12px 30px; text-decoration: none;
                          border-radius: 8px; font-weight: bold;">
                    Reset Password
                </a>
            </div>
            <p>If you didn't request this, please ignore this email.</p>
            <p>This link will expire in 1 hour.</p>
            <hr style="margin: 30px 0; border: 1px solid #eee;">
            <p style="color: #666; font-size: 12px;">
                If the button doesn't work, copy and paste this URL into your browser:<br>
                <span style="color: #1a2540; word-break: break-all;">{reset_url}</span>
            </p>
        </body>
    </html>
    """
    return await send_email(to_email, subject, html)
