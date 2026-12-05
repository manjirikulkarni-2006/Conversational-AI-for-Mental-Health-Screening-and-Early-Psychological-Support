from datetime import datetime
from typing import List, Literal, Optional

from pydantic import BaseModel, EmailStr, Field, field_validator


class UserRegisterRequest(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=150)
    email: EmailStr
    password: str = Field(..., min_length=8, max_length=128)
    confirm_password: str = Field(..., min_length=8, max_length=128)
    privacy_consent: bool
    memory_enabled: bool = False
    role: Literal["user", "therapist"] = "user"
    qualifications: Optional[str] = Field(None, max_length=255)
    specializations: Optional[List[str]] = None
    license_number: Optional[str] = Field(None, max_length=100)
    issuing_authority: Optional[str] = Field(None, max_length=150)

    @field_validator("full_name")
    @classmethod
    def clean_name(cls, v: str) -> str:
        cleaned = v.strip()
        if len(cleaned) < 2:
            raise ValueError("Full name must be at least 2 characters.")
        return cleaned

    @field_validator("privacy_consent")
    @classmethod
    def must_consent(cls, v: bool) -> bool:
        if not v:
            raise ValueError("Privacy consent is required to create an account.")
        return v

    @field_validator("confirm_password")
    @classmethod
    def passwords_match(cls, v: str, info) -> str:
        password = info.data.get("password")
        if password is not None and v != password:
            raise ValueError("Passwords do not match.")
        return v


class UserLoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=1)


class UserResponse(BaseModel):
    id: int
    full_name: str
    email: EmailStr
    role: str = "user"
    is_active: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserResponse


class UserProfileUpdate(BaseModel):
    full_name: Optional[str] = Field(None, min_length=2, max_length=150)
    email: Optional[EmailStr] = None


class UserPreferencesResponse(BaseModel):
    preferred_language: str
    theme_tone: str
    check_in_frequency: str
    daily_reminder_enabled: bool
    show_rag_sources: bool
    memory_enabled: bool
    allow_mood_context: bool
    allow_assessment_context: bool
    privacy_consent: bool
    privacy_consent_at: Optional[datetime] = None


class UserPreferencesUpdate(BaseModel):
    preferred_language: Optional[str] = Field(None, max_length=32)
    theme_tone: Optional[str] = Field(None, max_length=32)
    check_in_frequency: Optional[str] = Field(None, max_length=32)
    daily_reminder_enabled: Optional[bool] = None
    show_rag_sources: Optional[bool] = None
    memory_enabled: Optional[bool] = None
    allow_mood_context: Optional[bool] = None
    allow_assessment_context: Optional[bool] = None
