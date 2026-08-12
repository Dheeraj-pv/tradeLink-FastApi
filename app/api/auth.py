import logging

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy.ext.asyncio import AsyncSession

from ..core.database import get_db
from ..core.dependencies import get_current_user
from ..core.exceptions import AuthenticationError, ConflictError
from ..schemas.auth import (
    DisableTwoFactorRequest,
    DisableTwoFactorResponse,
    EnableTwoFactorRequest,
    EnableTwoFactorResponse,
    ForgotPasswordRequest,
    ForgotPasswordResponse,
    InitializeTwoFactorResponse,
    LoginRequest,
    LoginResponse,
    RegisterRequest,
    RegisterResponse,
    ResetPasswordRequest,
    ResetPasswordResponse,
    ValidateTokenResponse,
    VerifyTwoFactorLoginRequest,
)
from ..services.auth_service import AuthService

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/auth", tags=["authentication"])

# ── Health / test ────────────────────────────────────────────────────


@router.get("/test")
async def test():
    return {"message": "Auth module working"}


# ── Public endpoints ─────────────────────────────────────────────────


@router.post("/register", response_model=RegisterResponse, status_code=201)
async def register(
    request: RegisterRequest,
    db: AsyncSession = Depends(get_db),
):
    try:
        user = await AuthService.register(
            db=db,
            email=request.email,
            password=request.password,
            name=request.name,
            role=request.role.value,
            phone=request.phone,
            category_ids=request.category_ids,
        )
        return RegisterResponse(
            message="User registered successfully.",
            data={"user": user},
        )
    except ConflictError as e:
        raise HTTPException(status_code=409, detail=str(e))
    except Exception as e:
        logger.error(f"Registration error: {e}")
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/login", response_model=LoginResponse)
async def login(
    request: LoginRequest,
    response: Response,
    db: AsyncSession = Depends(get_db),
):
    try:
        result = await AuthService.login(
            db=db,
            email=request.email,
            password=request.password,
            response=response,
        )
        if result.get("requires_two_factor"):
            return LoginResponse(
                message="Two-factor authentication required.",
                data={
                    "requiresTwoFactor": True,
                    "pendingToken": result.get("pending_token"),
                },
            )
        return LoginResponse(
            message="Login successful.",
            data={"user": result.get("user")},
        )
    except AuthenticationError as e:
        raise HTTPException(status_code=401, detail=str(e))
    except Exception as e:
        logger.error(f"Login error: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.post("/logout")
async def logout(
    response: Response,
    current_user: dict = Depends(get_current_user),
):
    response.delete_cookie("auth_token")
    return {"message": "Logged out successfully"}


@router.get("/me")
async def get_me(current_user: dict = Depends(get_current_user)):
    return {
        "user": {
            "id": current_user["id"],
            "email": current_user["email"],
            "name": current_user["name"],
            "role": current_user["role"],
        }
    }


@router.post("/forgot-password", response_model=ForgotPasswordResponse)
async def forgot_password(
    request: ForgotPasswordRequest,
    db: AsyncSession = Depends(get_db),
):
    await AuthService.forgot_password(db=db, email=request.email)
    return ForgotPasswordResponse(
        message="If that email is registered, a reset link has been sent."
    )


@router.get("/reset-password/validate")
async def validate_reset_token(
    token: str,
    db: AsyncSession = Depends(get_db),
):
    result = await AuthService.validate_reset_token(db=db, token=token)
    return ValidateTokenResponse(
        message="Reset token validated successfully.",
        data=result,
    )


@router.post("/reset-password", response_model=ResetPasswordResponse)
async def reset_password(
    request: ResetPasswordRequest,
    response: Response,
    db: AsyncSession = Depends(get_db),
):
    try:
        result = await AuthService.reset_password(
            db=db,
            token=request.token,
            password=request.password,
            totp_code=request.totp_code,
            is_backup_code=request.is_backup_code,
        )
        if result.get("requires_two_factor"):
            return ResetPasswordResponse(
                message="Two-factor authentication required.",
                data={"requiresTwoFactor": True},
            )
        response.delete_cookie("auth_token")
        return ResetPasswordResponse(message="Password updated successfully.")
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


# ── 2FA endpoints ────────────────────────────────────────────────────


@router.post("/2fa/setup", response_model=InitializeTwoFactorResponse)
async def initialize_two_factor(
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    data = await AuthService.initialize_two_factor(db, current_user["id"])
    return InitializeTwoFactorResponse(
        message="Two-factor authentication initialized successfully.",
        data=data,
    )


@router.post("/2fa/enable", response_model=EnableTwoFactorResponse)
async def enable_two_factor(
    request: EnableTwoFactorRequest,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    backup_codes = await AuthService.enable_two_factor(
        db=db,
        user_id=current_user["id"],
        code=request.code,
    )
    return EnableTwoFactorResponse(
        message="Two-factor authentication enabled successfully.",
        data={"backupCodes": backup_codes},
    )


@router.post("/2fa/disable", response_model=DisableTwoFactorResponse)
async def disable_two_factor(
    request: DisableTwoFactorRequest,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await AuthService.disable_two_factor(
        db=db,
        user_id=current_user["id"],
        code=request.code,
        is_backup_code=request.is_backup_code,
    )
    return DisableTwoFactorResponse(message="Two-factor authentication disabled successfully.")


@router.post("/2fa/verify-login", response_model=dict)
async def verify_two_factor_login(
    request: VerifyTwoFactorLoginRequest,
    response: Response,
    db: AsyncSession = Depends(get_db),
):
    user = await AuthService.verify_two_factor_login(
        db=db,
        pending_token=request.pending_token,
        code=request.code,
        is_backup_code=request.is_backup_code,
        response=response,
    )
    return {
        "message": "Login successful.",
        "data": {"user": user},
    }
