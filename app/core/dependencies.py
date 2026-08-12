from typing import Any

from fastapi import Depends, Request
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError
from sqlalchemy.ext.asyncio import AsyncSession

from .database import get_db
from .exceptions import AuthenticationError, AuthorizationError
from .security import decode_token

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login", auto_error=False)


async def get_current_user(
    request: Request,
    db: AsyncSession = Depends(get_db),
    token: str | None = Depends(oauth2_scheme),
) -> dict[str, Any]:
    """Get the authenticated user from cookie or Authorization header."""
    auth_token = request.cookies.get("auth_token") or token
    if not auth_token:
        raise AuthenticationError("Not authenticated")

    try:
        payload = decode_token(auth_token)
        user_id = payload.get("sub")
        if not user_id:
            raise AuthenticationError("Invalid token")

        # Import here to avoid circular imports
        from ..repositories.auth_repository import AuthRepository

        user = await AuthRepository.find_user_for_2fa_login(db, user_id)
        if not user:
            raise AuthenticationError("User not found")

        # Check password version
        if payload.get("pv") != user.get("password_version"):
            raise AuthenticationError("Password changed, please login again")

        return {
            "id": user["id"],
            "email": user["email"],
            "name": user["name"],
            "role": user["user_role"],
        }
    except JWTError:
        raise AuthenticationError("Invalid token")


async def get_current_active_user(
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    """Get current active user (with additional checks if needed)."""
    # Add any additional checks here (e.g., email verified, account not locked)
    return current_user


async def get_current_customer(
    current_user: dict[str, Any] = Depends(get_current_active_user),
) -> dict[str, Any]:
    """Get current user and ensure they have the CUSTOMER role."""
    if current_user.get("role") != "CUSTOMER":
        raise AuthorizationError("Customer access required")
    return current_user


async def get_current_provider(
    current_user: dict[str, Any] = Depends(get_current_active_user),
) -> dict[str, Any]:
    """Get current user and ensure they have the PROVIDER role."""
    if current_user.get("role") != "PROVIDER":
        raise AuthorizationError("Provider access required")
    return current_user


async def get_current_user_optional(
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any] | None:
    """Get current user if authenticated, otherwise return None."""
    try:
        return await get_current_user(request, db)
    except AuthenticationError:
        return None


def require_role(role: str):
    """Dependency factory to require a specific role."""

    async def role_dependency(
        current_user: dict[str, Any] = Depends(get_current_user),
    ) -> dict[str, Any]:
        if current_user.get("role") != role:
            raise AuthorizationError(f"{role} access required")
        return current_user

    return role_dependency


async def get_current_user_id(
    current_user: dict[str, Any] = Depends(get_current_user),
) -> str:
    """Get just the current user ID."""
    return current_user["id"]
