import uuid
from datetime import datetime

from sqlalchemy import delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from ..models.password_reset import PasswordResetToken
from ..models.user import BackupCode, ProviderCategory, ProviderDetails, User


class AuthRepository:
    # ── User ──────────────────────────────────────────────────────────
    @staticmethod
    async def find_user_by_email(db: AsyncSession, email: str) -> User | None:
        stmt = select(User).where(User.email == email)
        result = await db.execute(stmt)
        return result.scalar_one_or_none()

    @staticmethod
    async def find_user_for_login(db: AsyncSession, email: str) -> dict | None:
        stmt = select(
            User.id,
            User.email,
            User.name,
            User.password,
            User.user_role,
            User.two_factor_enabled,
            User.password_version,
        ).where(User.email == email)
        result = await db.execute(stmt)
        row = result.first()
        if not row:
            return None
        return {
            "id": row.id,
            "email": row.email,
            "name": row.name,
            "password": row.password,
            "user_role": row.user_role,
            "two_factor_enabled": row.two_factor_enabled,
            "password_version": row.password_version,
        }

    @staticmethod
    async def find_user_for_2fa_login(db: AsyncSession, user_id: str) -> dict | None:
        stmt = select(
            User.id,
            User.email,
            User.name,
            User.user_role,
            User.two_factor_secret,
            User.password_version,
        ).where(User.id == user_id)
        result = await db.execute(stmt)
        row = result.first()
        if not row:
            return None
        return {
            "id": row.id,
            "email": row.email,
            "name": row.name,
            "user_role": row.user_role,
            "two_factor_secret": row.two_factor_secret,
            "password_version": row.password_version,
        }

    @staticmethod
    async def find_password_reset_user(db: AsyncSession, email: str) -> dict | None:
        stmt = select(User.id, User.email, User.name).where(User.email == email)
        result = await db.execute(stmt)
        row = result.first()
        if not row:
            return None
        return {"id": row.id, "email": row.email, "name": row.name}

    @staticmethod
    async def create_user(
        db: AsyncSession,
        email: str,
        password: str,
        name: str,
        role: str,
        phone: str | None = None,
        category_ids: list[int] | None = None,
    ) -> dict:
        user_id = str(uuid.uuid4())
        user = User(
            id=user_id,
            email=email,
            password=password,
            name=name,
            user_role=role,
            phone=phone,
        )
        db.add(user)

        if role == "PROVIDER" and category_ids:
            for cat_id in category_ids:
                pc = ProviderCategory(
                    id=str(uuid.uuid4()),
                    user_id=user_id,
                    category_id=cat_id,
                )
                db.add(pc)

        await db.commit()
        await db.refresh(user)
        return {
            "id": user.id,
            "email": user.email,
            "name": user.name,
            "user_role": user.user_role,
        }

    @staticmethod
    async def create_provider_details(db: AsyncSession, user_id: str) -> None:
        details = ProviderDetails(id=str(uuid.uuid4()), user_id=user_id)
        db.add(details)
        await db.commit()

    # ── 2FA ────────────────────────────────────────────────────────────
    @staticmethod
    async def get_two_factor_secret(db: AsyncSession, user_id: str) -> dict | None:
        stmt = select(User.two_factor_secret).where(User.id == user_id)
        result = await db.execute(stmt)
        secret = result.scalar_one_or_none()
        if secret is None:
            return None
        return {"two_factor_secret": secret}

    @staticmethod
    async def get_two_factor_settings(db: AsyncSession, user_id: str) -> dict | None:
        stmt = select(User.two_factor_enabled, User.two_factor_secret).where(User.id == user_id)
        result = await db.execute(stmt)
        row = result.first()
        if not row:
            return None
        return {
            "two_factor_enabled": row.two_factor_enabled,
            "two_factor_secret": row.two_factor_secret,
        }

    @staticmethod
    async def store_two_factor_secret(
        db: AsyncSession, user_id: str, encrypted_secret: str
    ) -> None:
        await db.execute(
            update(User).where(User.id == user_id).values(two_factor_secret=encrypted_secret)
        )
        await db.commit()

    @staticmethod
    async def enable_two_factor(
        db: AsyncSession, user_id: str, backup_codes_hashed: list[str]
    ) -> None:
        # Enable 2FA and insert backup codes in a transaction
        # We'll do it in two steps
        await db.execute(update(User).where(User.id == user_id).values(two_factor_enabled=True))
        for code_hash in backup_codes_hashed:
            bc = BackupCode(id=str(uuid.uuid4()), user_id=user_id, code=code_hash, used=False)
            db.add(bc)
        await db.commit()

    @staticmethod
    async def disable_two_factor(db: AsyncSession, user_id: str) -> None:
        # Disable 2FA and remove all backup codes
        await db.execute(
            update(User)
            .where(User.id == user_id)
            .values(two_factor_enabled=False, two_factor_secret=None)
        )
        await db.execute(delete(BackupCode).where(BackupCode.user_id == user_id))
        await db.commit()

    @staticmethod
    async def get_backup_codes_for_user(
        db: AsyncSession, user_id: str, include_used: bool = False
    ) -> list[BackupCode]:
        stmt = select(BackupCode).where(BackupCode.user_id == user_id)
        if not include_used:
            stmt = stmt.where(not BackupCode.used)
        result = await db.execute(stmt)
        return result.scalars().all()

    @staticmethod
    async def mark_backup_code_used(db: AsyncSession, code_id: str) -> None:
        await db.execute(update(BackupCode).where(BackupCode.id == code_id).values(used=True))
        await db.commit()

    # ── Password Reset ──────────────────────────────────────────────
    @staticmethod
    async def replace_password_reset_token(
        db: AsyncSession,
        user_id: str,
        hashed_token: str,
        expires_at: datetime,
    ) -> None:
        # Delete existing tokens
        await db.execute(delete(PasswordResetToken).where(PasswordResetToken.user_id == user_id))
        # Create new
        token = PasswordResetToken(
            id=str(uuid.uuid4()),
            user_id=user_id,
            token=hashed_token,
            expires_at=expires_at,
        )
        db.add(token)
        await db.commit()

    @staticmethod
    async def find_password_reset_token(db: AsyncSession, hashed_token: str) -> dict | None:
        stmt = (
            select(
                PasswordResetToken.id,
                PasswordResetToken.user_id,
                PasswordResetToken.expires_at,
                User.two_factor_enabled,
                User.two_factor_secret,
            )
            .join(User, PasswordResetToken.user_id == User.id)
            .where(PasswordResetToken.token == hashed_token)
        )
        result = await db.execute(stmt)
        row = result.first()
        if not row:
            return None
        return {
            "id": row.id,
            "user_id": row.user_id,
            "expires_at": row.expires_at,
            "two_factor_enabled": row.two_factor_enabled,
            "two_factor_secret": row.two_factor_secret,
        }

    @staticmethod
    async def validate_password_reset_token(db: AsyncSession, hashed_token: str) -> dict | None:
        stmt = (
            select(
                PasswordResetToken.expires_at,
                User.two_factor_enabled,
            )
            .join(User, PasswordResetToken.user_id == User.id)
            .where(PasswordResetToken.token == hashed_token)
        )
        result = await db.execute(stmt)
        row = result.first()
        if not row:
            return None
        return {
            "expires_at": row.expires_at,
            "user": {"two_factor_enabled": row.two_factor_enabled},
        }

    @staticmethod
    async def delete_password_reset_token(db: AsyncSession, token_id: str) -> None:
        await db.execute(delete(PasswordResetToken).where(PasswordResetToken.id == token_id))
        await db.commit()

    @staticmethod
    async def reset_password(db: AsyncSession, user_id: str, hashed_password: str) -> None:
        # Update password and increment version
        await db.execute(
            update(User)
            .where(User.id == user_id)
            .values(
                password=hashed_password,
                password_version=User.password_version + 1,
            )
        )
        # Delete all reset tokens for user
        await db.execute(delete(PasswordResetToken).where(PasswordResetToken.user_id == user_id))
        await db.commit()
