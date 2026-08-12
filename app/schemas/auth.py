from enum import StrEnum

from pydantic import BaseModel, EmailStr, Field, field_validator


class UserRole(StrEnum):
    CUSTOMER = "CUSTOMER"
    PROVIDER = "PROVIDER"


# ── Requests ────────────────────────────────────────────────────────────


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class RegisterRequest(BaseModel):
    name: str = Field(..., min_length=1)
    email: EmailStr
    password: str = Field(..., min_length=8)
    phone: str | None = None
    role: UserRole
    category_ids: list[int] = []

    @field_validator("password")
    @classmethod
    def validate_password(cls, v: str) -> str:
        if not any(c.isupper() for c in v):
            raise ValueError("Must contain at least one uppercase letter")
        if not any(c.islower() for c in v):
            raise ValueError("Must contain at least one lowercase letter")
        if not any(c.isdigit() for c in v):
            raise ValueError("Must contain at least one number")
        if not any(c in '!@#$%^&*(),.?":{}|<>' for c in v):
            raise ValueError("Must contain at least one special character")
        return v


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class ResetPasswordRequest(BaseModel):
    token: str
    password: str = Field(..., min_length=8)
    totp_code: str | None = None
    is_backup_code: bool = False

    @field_validator("password")
    @classmethod
    def validate_password(cls, v: str) -> str:
        # same as above
        if not any(c.isupper() for c in v):
            raise ValueError("Must contain at least one uppercase letter")
        if not any(c.islower() for c in v):
            raise ValueError("Must contain at least one lowercase letter")
        if not any(c.isdigit() for c in v):
            raise ValueError("Must contain at least one number")
        if not any(c in '!@#$%^&*(),.?":{}|<>' for c in v):
            raise ValueError("Must contain at least one special character")
        return v


class EnableTwoFactorRequest(BaseModel):
    code: str


class DisableTwoFactorRequest(BaseModel):
    code: str
    is_backup_code: bool = False


class VerifyTwoFactorLoginRequest(BaseModel):
    pending_token: str
    code: str
    is_backup_code: bool = False


# ── Responses ───────────────────────────────────────────────────────────


class UserResponse(BaseModel):
    id: str
    email: str
    name: str
    role: str


class LoginResponse(BaseModel):
    message: str
    data: dict


class RegisterResponse(BaseModel):
    message: str
    data: dict


class ResetPasswordResponse(BaseModel):
    message: str
    data: dict | None = None


class ForgotPasswordResponse(BaseModel):
    message: str


class EnableTwoFactorResponse(BaseModel):
    message: str
    data: dict


class DisableTwoFactorResponse(BaseModel):
    message: str


class InitializeTwoFactorResponse(BaseModel):
    message: str
    data: dict


class ValidateTokenResponse(BaseModel):
    message: str
    data: dict
