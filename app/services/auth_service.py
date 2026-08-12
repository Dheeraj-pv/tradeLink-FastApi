import logging
from datetime import datetime, timedelta
from typing import Any

from fastapi import Response
from sqlalchemy.ext.asyncio import AsyncSession

from ..core.config import settings
from ..core.crypto import decrypt, encrypt
from ..core.email import send_password_reset_email
from ..core.exceptions import (
    AuthenticationError,
    ConflictError,
    NotFoundError,
    ValidationError,
)
from ..core.security import (
    create_access_token,
    create_pending_token,
    generate_backup_codes,
    generate_reset_token,
    generate_totp_secret,
    get_totp_uri,
    hash_backup_code,
    hash_password,
    hash_reset_token,
    verify_password,
    verify_pending_token,  # ✅ ADD THIS
    verify_totp_code,
)
from ..repositories.auth_repository import AuthRepository

logger = logging.getLogger(__name__)

# ... rest of your AuthService class


class AuthService:
    @staticmethod
    async def register(
        db: AsyncSession,
        email: str,
        password: str,
        name: str,
        role: str,
        phone: str | None = None,
        category_ids: list[int] | None = None,
    ) -> dict[str, Any]:
        """Register a new user.

        Handles password hashing with bcrypt (72-byte limit).
        """
        # Check existing
        existing = await AuthRepository.find_user_by_email(db, email)
        if existing:
            raise ConflictError("Email already registered")

        # Hash password - handles bcrypt's 72-byte limit
        try:
            hashed = hash_password(password)
        except Exception as e:
            logger.error(f"Password hashing failed: {str(e)}")
            raise ValidationError("Password could not be hashed")

        # Create user
        user = await AuthRepository.create_user(
            db=db,
            email=email,
            password=hashed,
            name=name,
            role=role,
            phone=phone,
            category_ids=category_ids,
        )

        if role == "PROVIDER":
            await AuthRepository.create_provider_details(db, user["id"])

        logger.info(f"User registered successfully: {user['id']}")
        return user

    @staticmethod
    async def login(
        db: AsyncSession,
        email: str,
        password: str,
        response: Response,
    ) -> dict[str, Any]:
        """Authenticate a user with email and password.

        Handles both regular login and 2FA-enabled accounts.
        """
        user = await AuthRepository.find_user_for_login(db, email)
        if not user:
            raise AuthenticationError("Invalid credentials")

        # Verify password - handles bcrypt's 72-byte limit
        try:
            if not verify_password(password, user["password"]):
                raise AuthenticationError("Invalid credentials")
        except Exception as e:
            logger.error(f"Password verification failed: {str(e)}")
            raise AuthenticationError("Invalid credentials")

        # Check 2FA
        if user["two_factor_enabled"]:
            pending_token = create_pending_token({"sub": user["id"]})
            return {"requires_two_factor": True, "pending_token": pending_token}

        # Create session
        access_token = create_access_token(
            {
                "sub": user["id"],
                "pv": user["password_version"],
            }
        )
        response.set_cookie(
            key="auth_token",
            value=access_token,
            httponly=True,
            secure=settings.APP_ENV == "production",
            samesite="lax",
            max_age=60 * 60 * 24 * 7,  # 7 days
        )

        logger.info(f"User logged in successfully: {user['id']}")
        return {
            "requires_two_factor": False,
            "user": {
                "id": user["id"],
                "email": user["email"],
                "name": user["name"],
                "role": user["user_role"],
            },
        }

    @staticmethod
    async def verify_two_factor_login(
        db: AsyncSession,
        pending_token: str,
        code: str,
        is_backup_code: bool,
        response: Response,
    ) -> dict[str, Any]:
        """Verify 2FA code during login."""
        payload = verify_pending_token(pending_token)
        if not payload:
            raise AuthenticationError("Invalid or expired pending token")

        user_id = payload.get("sub")
        user = await AuthRepository.find_user_for_2fa_login(db, user_id)
        if not user:
            raise AuthenticationError("User not found")

        if not user["two_factor_secret"]:
            raise AuthenticationError("2FA not set up")

        # Verify code
        if is_backup_code:
            # Check backup codes
            backup_codes = await AuthRepository.get_backup_codes_for_user(
                db, user_id, include_used=False
            )
            found = None
            for bc in backup_codes:
                if hash_backup_code(code) == bc.code:
                    found = bc
                    break
            if not found:
                raise ValidationError("Invalid backup code")
            await AuthRepository.mark_backup_code_used(db, found.id)
        else:
            # TOTP
            try:
                secret = decrypt(user["two_factor_secret"])
                if not verify_totp_code(secret, code):
                    raise ValidationError("Invalid TOTP code")
            except Exception as e:
                logger.error(f"TOTP verification error: {str(e)}")
                raise ValidationError("Invalid TOTP code")

        # Create session
        access_token = create_access_token(
            {
                "sub": user["id"],
                "pv": user["password_version"],
            }
        )
        response.set_cookie(
            key="auth_token",
            value=access_token,
            httponly=True,
            secure=settings.APP_ENV == "production",
            samesite="lax",
            max_age=60 * 60 * 24 * 7,
        )

        logger.info(f"2FA login successful: {user['id']}")
        return {
            "id": user["id"],
            "email": user["email"],
            "name": user["name"],
            "role": user["user_role"],
        }

    @staticmethod
    async def forgot_password(db: AsyncSession, email: str) -> None:
        """Request a password reset.

        Always returns success to prevent email enumeration.
        """
        user = await AuthRepository.find_password_reset_user(db, email)
        if not user:
            # Silent fail to prevent enumeration
            return

        raw_token = generate_reset_token()
        hashed = hash_reset_token(raw_token)
        expires_at = datetime.utcnow() + timedelta(hours=1)

        await AuthRepository.replace_password_reset_token(db, user["id"], hashed, expires_at)

        reset_url = f"{settings.NEXT_PUBLIC_APP_URL}/auth/reset-password?token={raw_token}"

        try:
            await send_password_reset_email(email, reset_url)
            logger.info(f"Password reset email sent to: {email}")
        except Exception as e:
            logger.error(f"Failed to send password reset email: {str(e)}")

    @staticmethod
    async def validate_reset_token(db: AsyncSession, token: str) -> dict[str, Any]:
        """Validate a password reset token."""
        hashed = hash_reset_token(token)
        reset_token = await AuthRepository.validate_password_reset_token(db, hashed)
        if not reset_token or reset_token["expires_at"] < datetime.utcnow():
            return {"valid": False}

        return {
            "valid": True,
            "requiresTwoFactor": reset_token["user"]["two_factor_enabled"],
        }

    @staticmethod
    async def reset_password(
        db: AsyncSession,
        token: str,
        password: str,
        totp_code: str | None = None,
        is_backup_code: bool = False,
    ) -> dict[str, Any]:
        """Reset a user's password using a valid reset token."""
        hashed = hash_reset_token(token)
        reset_token = await AuthRepository.find_password_reset_token(db, hashed)
        if not reset_token or reset_token["expires_at"] < datetime.utcnow():
            raise ValidationError("Invalid or expired token")

        user_id = reset_token["user_id"]
        two_factor_enabled = reset_token["two_factor_enabled"]

        # 2FA check if enabled
        if two_factor_enabled:
            if not totp_code:
                return {"requires_two_factor": True}

            try:
                secret = decrypt(reset_token["two_factor_secret"])
                if is_backup_code:
                    # Check backup code
                    backup_codes = await AuthRepository.get_backup_codes_for_user(
                        db, user_id, include_used=False
                    )
                    found = None
                    for bc in backup_codes:
                        if hash_backup_code(totp_code) == bc.code:
                            found = bc
                            break
                    if not found:
                        raise ValidationError("Invalid backup code")
                    await AuthRepository.mark_backup_code_used(db, found.id)
                else:
                    if not verify_totp_code(secret, totp_code):
                        raise ValidationError("Invalid TOTP code")
            except Exception as e:
                logger.error(f"2FA verification error during password reset: {str(e)}")
                raise ValidationError("Invalid authentication code")

        # Update password
        try:
            hashed_password = hash_password(password)
            await AuthRepository.reset_password(db, user_id, hashed_password)
        except Exception as e:
            logger.error(f"Password reset failed: {str(e)}")
            raise ValidationError("Failed to reset password")

        logger.info(f"Password reset successful for user: {user_id}")
        return {}

    @staticmethod
    async def initialize_two_factor(db: AsyncSession, user_id: str) -> dict[str, Any]:
        """Initialize 2FA setup for a user."""
        # Check if already enabled
        user = await AuthRepository.find_user_for_2fa_login(db, user_id)
        if not user:
            raise NotFoundError("User not found")
        if user.get("two_factor_enabled"):
            raise ValidationError("2FA is already enabled")

        secret = generate_totp_secret()
        encrypted = encrypt(secret)
        await AuthRepository.store_two_factor_secret(db, user_id, encrypted)

        # Generate QR code
        try:
            import base64
            from io import BytesIO

            import qrcode

            uri = get_totp_uri(secret, user["email"])
            qr = qrcode.QRCode(version=1, box_size=10, border=5)
            qr.add_data(uri)
            qr.make(fit=True)
            img = qr.make_image(fill_color="black", back_color="white")
            buffered = BytesIO()
            img.save(buffered, format="PNG")
            qr_b64 = base64.b64encode(buffered.getvalue()).decode()
        except Exception as e:
            logger.error(f"QR code generation failed: {str(e)}")
            raise ValidationError("Failed to generate QR code")

        # Generate backup codes (plain)
        backup_codes = generate_backup_codes()

        logger.info(f"2FA initialized for user: {user_id}")
        return {
            "secret": secret,
            "qrCode": f"data:image/png;base64,{qr_b64}",
            "backupCodes": backup_codes,
        }

    @staticmethod
    async def enable_two_factor(db: AsyncSession, user_id: str, code: str) -> list[str]:
        """Enable 2FA for a user after verifying the TOTP code."""
        user = await AuthRepository.find_user_for_2fa_login(db, user_id)
        if not user:
            raise NotFoundError("User not found")
        if not user["two_factor_secret"]:
            raise ValidationError("2FA not initialized")

        try:
            secret = decrypt(user["two_factor_secret"])
            if not verify_totp_code(secret, code):
                raise ValidationError("Invalid TOTP code")
        except Exception as e:
            logger.error(f"TOTP verification error during 2FA enable: {str(e)}")
            raise ValidationError("Invalid TOTP code")

        # Generate backup codes (hashed for storage)
        backup_codes_plain = generate_backup_codes()
        backup_codes_hashed = [hash_backup_code(c) for c in backup_codes_plain]

        await AuthRepository.enable_two_factor(db, user_id, backup_codes_hashed)

        logger.info(f"2FA enabled for user: {user_id}")
        return backup_codes_plain

    @staticmethod
    async def disable_two_factor(
        db: AsyncSession,
        user_id: str,
        code: str,
        is_backup_code: bool = False,
    ) -> None:
        """Disable 2FA for a user after verifying the code."""
        user = await AuthRepository.get_two_factor_settings(db, user_id)
        if not user:
            raise NotFoundError("User not found")
        if not user["two_factor_enabled"]:
            raise ValidationError("2FA is not enabled")

        if is_backup_code:
            # Check backup code
            backup_codes = await AuthRepository.get_backup_codes_for_user(
                db, user_id, include_used=False
            )
            found = None
            for bc in backup_codes:
                if hash_backup_code(code) == bc.code:
                    found = bc
                    break
            if not found:
                raise ValidationError("Invalid backup code")
            await AuthRepository.mark_backup_code_used(db, found.id)
        else:
            # TOTP
            try:
                secret = decrypt(user["two_factor_secret"])
                if not verify_totp_code(secret, code):
                    raise ValidationError("Invalid TOTP code")
            except Exception as e:
                logger.error(f"TOTP verification error during 2FA disable: {str(e)}")
                raise ValidationError("Invalid TOTP code")

        await AuthRepository.disable_two_factor(db, user_id)
        logger.info(f"2FA disabled for user: {user_id}")
