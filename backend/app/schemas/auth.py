from datetime import datetime
from typing import List, Literal, Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.security.guardrails import normalize_allergens, normalize_diet

DietType = Literal["veg", "jain", "eggetarian", "nonveg"]


class SignupRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(min_length=2, max_length=120)
    city: str = Field(default="Bengaluru", min_length=2, max_length=64)
    diet: str = Field(default="veg")
    allergens: List[str] = Field(default_factory=list)
    default_budget: Optional[int] = Field(default=None, ge=50, le=50000)

    @field_validator("diet")
    @classmethod
    def _val_diet(cls, v: str) -> str:
        return normalize_diet(v)

    @field_validator("allergens")
    @classmethod
    def _val_allergens(cls, v: List[str]) -> List[str]:
        return normalize_allergens(v)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class EvalTokenRequest(BaseModel):
    diet: str = Field(default="veg")
    allergens: List[str] = Field(default_factory=list)
    city: str = Field(default="Bengaluru", min_length=2, max_length=64)
    budget: Optional[int] = Field(default=None, ge=1, le=100000)

    @field_validator("diet")
    @classmethod
    def _val_diet(cls, v: str) -> str:
        return normalize_diet(v)

    @field_validator("allergens")
    @classmethod
    def _val_allergens(cls, v: List[str]) -> List[str]:
        return normalize_allergens(v)


class EvalTokenResponse(BaseModel):
    token: str


class AddressCreate(BaseModel):
    label: str = Field(default="Home", min_length=1, max_length=64)
    line1: str = Field(min_length=3, max_length=255)
    line2: Optional[str] = Field(default=None, max_length=255)
    city: str = Field(min_length=2, max_length=64)
    pincode: Optional[str] = Field(default=None, max_length=16)
    lat: Optional[float] = Field(default=None, ge=-90, le=90)
    lng: Optional[float] = Field(default=None, ge=-180, le=180)
    is_default: bool = False


class AddressOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    label: str
    line1: str
    line2: Optional[str] = None
    city: str
    pincode: Optional[str] = None
    lat: float
    lng: float
    is_default: bool
    created_at: datetime


class ProfileUpdate(BaseModel):
    full_name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    phone: Optional[str] = Field(default=None, max_length=32)
    city: Optional[str] = Field(default=None, min_length=2, max_length=64)
    diet: Optional[str] = None
    allergens: Optional[List[str]] = None
    default_budget: Optional[int] = Field(default=None, ge=50, le=50000)

    @field_validator("diet")
    @classmethod
    def _val_diet(cls, v: Optional[str]) -> Optional[str]:
        return normalize_diet(v) if v is not None else None

    @field_validator("allergens")
    @classmethod
    def _val_allergens(cls, v: Optional[List[str]]) -> Optional[List[str]]:
        return normalize_allergens(v) if v is not None else None


class PreferencesUpdate(BaseModel):
    preferred_cuisines: Optional[List[str]] = None
    max_spice_level: Optional[int] = Field(default=None, ge=0, le=5)
    max_delivery_minutes: Optional[int] = Field(default=None, ge=10, le=120)
    avoid_ingredients: Optional[List[str]] = None
    notes: Optional[str] = Field(default=None, max_length=500)
    theme: Optional[Literal["light", "dark"]] = None


class ProfileOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    phone: Optional[str] = None
    city: str
    diet: str
    allergens: List[str]
    default_budget: Optional[int] = None
    avatar_url: Optional[str] = None


class PreferencesOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    preferred_cuisines: List[str]
    max_spice_level: int
    max_delivery_minutes: Optional[int] = None
    avoid_ingredients: List[str]
    notes: Optional[str] = None
    theme: str


class UserOut(BaseModel):
    id: str
    email: str
    full_name: str
    is_eval_user: bool
    profile: ProfileOut
    preferences: PreferencesOut
    addresses: List[AddressOut] = Field(default_factory=list)
    created_at: datetime


class AuthResponse(BaseModel):
    token: str
    token_type: str = "bearer"
    user: UserOut


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class ForgotPasswordResponse(BaseModel):
    message: str
    expires_in_seconds: int
    resend_cooldown_seconds: int


class VerifyResetOtpRequest(BaseModel):
    email: EmailStr
    otp: str = Field(min_length=6, max_length=6, pattern=r"^\d{6}$")


class VerifyResetOtpResponse(BaseModel):
    verified: bool
    reset_token: str
    expires_in_seconds: int
    message: str


class ResetPasswordRequest(BaseModel):
    reset_token: str = Field(min_length=20, max_length=256)
    new_password: str = Field(min_length=8, max_length=128)
    confirm_password: str = Field(min_length=8, max_length=128)

    @field_validator("new_password")
    @classmethod
    def _val_strong_password(cls, v: str) -> str:
        import re

        if len(v) < 8:
            raise ValueError("Password must be at least 8 characters long.")
        if not re.search(r"[A-Z]", v):
            raise ValueError("Password must contain at least one uppercase letter.")
        if not re.search(r"[a-z]", v):
            raise ValueError("Password must contain at least one lowercase letter.")
        if not re.search(r"\d", v):
            raise ValueError("Password must contain at least one number.")
        if not re.search(r"[^A-Za-z0-9]", v):
            raise ValueError("Password must contain at least one special character.")
        return v


class ResetPasswordResponse(BaseModel):
    message: str
