import base64
import hashlib
import logging
import secrets
from datetime import datetime, timedelta
from io import BytesIO
from typing import Any

import bcrypt
import pyotp
import qrcode
from jose import JWTError, jwt

from .config import settings

logger = logging.getLogger(__name__)

# ── Password Hashing (Direct bcrypt) ──────────────────────────────────


def hash_password(password: str) -> str:
    """Hash a password using bcrypt directly.

    Bcrypt has a maximum password length of 72 bytes.
    This function handles passwords longer than 72 bytes by truncating them.
    """
    try:
        logger.info(f"Hashing password of length: {len(password)}")

        if not password:
            raise ValueError("Password cannot be empty")

        # Encode password to bytes
        password_bytes = password.encode("utf-8")

        # Truncate to 72 bytes if needed
        if len(password_bytes) > 72:
            password_bytes = password_bytes[:72]
            logger.info("Password truncated to 72 bytes")

        # Generate salt and hash
        salt = bcrypt.gensalt(rounds=12)
        hashed = bcrypt.hashpw(password_bytes, salt)

        # Return as string
        result = hashed.decode("utf-8")
        logger.info("Password hashed successfully")
        return result

    except Exception as e:
        logger.error(f"Password hashing error: {str(e)}")
        raise ValueError(f"Password could not be hashed: {str(e)}")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a plain password against a hashed password."""
    try:
        # Encode passwords to bytes
        plain_bytes = plain_password.encode("utf-8")
        hashed_bytes = hashed_password.encode("utf-8")

        # Truncate to 72 bytes if needed
        if len(plain_bytes) > 72:
            plain_bytes = plain_bytes[:72]

        return bcrypt.checkpw(plain_bytes, hashed_bytes)

    except Exception as e:
        logger.error(f"Password verification error: {str(e)}")
        return False


# ── JWT ──────────────────────────────────────────────────────────────────


def create_access_token(
    data: dict[str, Any],
    expires_delta: timedelta | None = None,
) -> str:
    """Create a JWT access token."""
    to_encode = data.copy()

    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(days=7)

    to_encode.update({"exp": expire, "iat": datetime.utcnow()})

    return jwt.encode(
        to_encode,
        settings.JWT_SECRET,
        algorithm=settings.JWT_ALGORITHM,
    )


def decode_token(token: str) -> dict[str, Any]:
    """Decode a JWT token."""
    try:
        payload = jwt.decode(
            token,
            settings.JWT_SECRET,
            algorithms=[settings.JWT_ALGORITHM],
        )
        return payload
    except JWTError as e:
        raise ValueError(f"Invalid token: {str(e)}")


def create_pending_token(data: dict[str, Any]) -> str:
    """Create a pending token for 2FA verification."""
    expire = datetime.utcnow() + timedelta(minutes=settings.JWT_PENDING_EXPIRES_IN)
    to_encode = data.copy()
    to_encode.update({"exp": expire, "iat": datetime.utcnow(), "stage": "2fa_pending"})
    return jwt.encode(
        to_encode,
        settings.JWT_PENDING_SECRET,
        algorithm=settings.JWT_ALGORITHM,
    )


def verify_pending_token(token: str) -> dict[str, Any] | None:
    """Verify a pending 2FA token."""
    try:
        payload = jwt.decode(
            token,
            settings.JWT_PENDING_SECRET,
            algorithms=[settings.JWT_ALGORITHM],
        )
        if payload.get("stage") != "2fa_pending":
            return None
        return payload
    except JWTError:
        return None


# ── TOTP (2FA) ──────────────────────────────────────────────────────────


def generate_totp_secret() -> str:
    """Generate a TOTP secret for 2FA."""
    return pyotp.random_base32()


def get_totp_uri(secret: str, email: str) -> str:
    """Get TOTP URI for QR code generation."""
    totp = pyotp.TOTP(secret)
    return totp.provisioning_uri(name=email, issuer_name="TradeLink")


def verify_totp_code(secret: str, code: str, window: int = 1) -> bool:
    """Verify a TOTP code."""
    try:
        totp = pyotp.TOTP(secret)
        return totp.verify(code, valid_window=window)
    except Exception:
        return False


def generate_qr_code(uri: str) -> str:
    """Generate a QR code as base64 encoded image."""
    qr = qrcode.QRCode(version=1, box_size=10, border=5)
    qr.add_data(uri)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white")

    buffered = BytesIO()
    img.save(buffered, format="PNG")
    return base64.b64encode(buffered.getvalue()).decode()


# ── Backup Codes ────────────────────────────────────────────────────────


def generate_backup_codes(count: int = 8, code_length: int = 10) -> list[str]:
    """Generate backup codes for 2FA recovery."""
    codes = []
    for _ in range(count):
        code = secrets.token_hex(code_length // 2)
        codes.append(code.upper())
    return codes


def hash_backup_code(code: str) -> str:
    """Hash a backup code for secure storage."""
    return hashlib.sha256(code.encode()).hexdigest()


def verify_backup_code(hashed_code: str, plain_code: str) -> bool:
    """Verify a backup code against its hash."""
    return hash_backup_code(plain_code) == hashed_code


# ── Password Reset Tokens ──────────────────────────────────────────────


def generate_reset_token() -> str:
    """Generate a password reset token."""
    return secrets.token_hex(32)


def hash_reset_token(token: str) -> str:
    """Hash a password reset token."""
    return hashlib.sha256(token.encode()).hexdigest()


# ── Random Password ────────────────────────────────────────────────────


def generate_random_password(length: int = 16) -> str:
    """Generate a cryptographically secure random password."""
    alphabet = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789!@#$%^&*()"
    return "".join(secrets.choice(alphabet) for _ in range(length))


# ── Encryption Helpers ─────────────────────────────────────────────────


def encrypt_token(token: str) -> str:
    """Encrypt a token (alias for consistency)."""
    from .crypto import encrypt

    return encrypt(token)


def decrypt_token(encrypted: str) -> str:
    """Decrypt a token (alias for consistency)."""
    from .crypto import decrypt

    return decrypt(encrypted)
