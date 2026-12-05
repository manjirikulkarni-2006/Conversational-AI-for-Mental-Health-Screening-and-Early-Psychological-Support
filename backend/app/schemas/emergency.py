from datetime import datetime
import re
from typing import Optional

from pydantic import BaseModel, Field, field_validator


class EmergencyContactCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=150)
    relationship: str = Field(..., min_length=2, max_length=80)
    country_code: str = Field(default="+91", min_length=2, max_length=12)
    primary_phone: str = Field(..., min_length=6, max_length=30)
    alternative_phone: Optional[str] = Field(None, max_length=30)
    consent_confirmed: bool
    notes: Optional[str] = Field(None, max_length=300)

    @field_validator("name", "relationship")
    @classmethod
    def clean_non_empty(cls, v: str) -> str:
        cleaned = v.strip()
        if len(cleaned) < 2:
            raise ValueError("Must be at least 2 characters.")
        return cleaned

    @field_validator("country_code")
    @classmethod
    def validate_country_code(cls, v: str) -> str:
        cleaned = v.strip()
        if not re.match(r"^\+[0-9]{1,4}$", cleaned):
            raise ValueError("Country code must start with '+' followed by 1 to 4 digits (e.g., +91, +1).")
        return cleaned

    @field_validator("primary_phone")
    @classmethod
    def validate_primary_phone(cls, v: str) -> str:
        cleaned = v.strip()
        digits = re.sub(r"\D", "", cleaned)
        if len(digits) < 6 or len(digits) > 15:
            raise ValueError("Primary mobile number must contain 6 to 15 digits.")
        return cleaned

    @field_validator("alternative_phone")
    @classmethod
    def validate_alt_phone(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        cleaned = v.strip()
        if not cleaned:
            return None
        digits = re.sub(r"\D", "", cleaned)
        if len(digits) < 6 or len(digits) > 15:
            raise ValueError("Alternative number must contain 6 to 15 digits when provided.")
        return cleaned

    @field_validator("consent_confirmed")
    @classmethod
    def must_confirm_consent(cls, v: bool) -> bool:
        if not v:
            raise ValueError("Consent confirmation is required to save an emergency contact.")
        return v


class EmergencyContactUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=2, max_length=150)
    relationship: Optional[str] = Field(None, min_length=2, max_length=80)
    country_code: Optional[str] = Field(None, min_length=2, max_length=12)
    primary_phone: Optional[str] = Field(None, min_length=6, max_length=30)
    alternative_phone: Optional[str] = Field(None, max_length=30)
    consent_confirmed: Optional[bool] = None
    notes: Optional[str] = Field(None, max_length=300)

    @field_validator("country_code")
    @classmethod
    def validate_country_code(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        cleaned = v.strip()
        if not re.match(r"^\+[0-9]{1,4}$", cleaned):
            raise ValueError("Country code must start with '+' followed by 1 to 4 digits.")
        return cleaned

    @field_validator("primary_phone")
    @classmethod
    def validate_primary_phone(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        cleaned = v.strip()
        digits = re.sub(r"\D", "", cleaned)
        if len(digits) < 6 or len(digits) > 15:
            raise ValueError("Primary mobile number must contain 6 to 15 digits.")
        return cleaned

    @field_validator("alternative_phone")
    @classmethod
    def validate_alt_phone(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        cleaned = v.strip()
        if not cleaned:
            return None
        digits = re.sub(r"\D", "", cleaned)
        if len(digits) < 6 or len(digits) > 15:
            raise ValueError("Alternative number must contain 6 to 15 digits.")
        return cleaned

    @field_validator("consent_confirmed")
    @classmethod
    def validate_consent_if_present(cls, v: Optional[bool]) -> Optional[bool]:
        if v is False:
            raise ValueError("Consent confirmation cannot be revoked while retaining the contact; delete the contact instead.")
        return v


class EmergencyContactResponse(BaseModel):
    id: int
    name: str
    relationship: str
    country_code: str
    primary_phone: str
    alternative_phone: Optional[str] = None
    consent_confirmed: bool
    consent_confirmed_at: datetime
    notes: Optional[str] = None
    created_at: datetime
    updated_at: datetime
