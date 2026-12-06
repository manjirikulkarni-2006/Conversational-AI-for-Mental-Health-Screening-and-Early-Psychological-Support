import re
from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, Field, field_validator, model_validator

COUNTRY_CODE_RE = re.compile(r"^\+[1-9]\d{0,3}$")


def normalize_country_code(code: Optional[str]) -> Optional[str]:
    if code is None:
        return None
    cleaned = code.strip()
    if not cleaned:
        return None
    if not COUNTRY_CODE_RE.match(cleaned):
        raise ValueError("Country code must start with '+' followed by 1 to 4 digits (e.g., +91, +1).")
    return cleaned


def normalize_phone_number(number: Optional[str], label: str = "Mobile number") -> Optional[str]:
    if number is None:
        return None
    cleaned = re.sub(r"[\s\-()]+", "", number.strip())
    if not cleaned:
        return None
    if not cleaned.isdigit() or not (7 <= len(cleaned) <= 15):
        raise ValueError(f"{label} must contain 7 to 15 digits.")
    return cleaned


class EmergencyContactBase(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=150)
    relationship: str = Field(..., min_length=2, max_length=80)
    country_code: str = Field(..., min_length=2, max_length=10)
    mobile_number: str = Field(..., min_length=7, max_length=25)
    alt_country_code: Optional[str] = Field(None, max_length=10)
    alt_mobile_number: Optional[str] = Field(None, max_length=25)
    authorization_confirmed: bool
    is_primary: bool = False

    @field_validator("full_name", "relationship")
    @classmethod
    def clean_text(cls, v: str) -> str:
        cleaned = v.strip()
        if len(cleaned) < 2:
            raise ValueError("Must be at least 2 characters.")
        return cleaned

    @field_validator("country_code")
    @classmethod
    def validate_country_code(cls, v: str) -> str:
        res = normalize_country_code(v)
        if not res:
            raise ValueError("Country code is required.")
        return res

    @field_validator("mobile_number")
    @classmethod
    def validate_mobile_number(cls, v: str) -> str:
        res = normalize_phone_number(v, "Mobile number")
        if not res:
            raise ValueError("Mobile number is required.")
        return res

    @field_validator("authorization_confirmed")
    @classmethod
    def must_confirm_auth(cls, v: bool) -> bool:
        if not v:
            raise ValueError("You must confirm that you are authorized to provide these contact details.")
        return v

    @model_validator(mode="after")
    def validate_alt_contact(self):
        alt_num = normalize_phone_number(self.alt_mobile_number, "Alternative contact number")
        if alt_num:
            alt_cc = normalize_country_code(self.alt_country_code or self.country_code)
            self.alt_mobile_number = alt_num
            self.alt_country_code = alt_cc
        else:
            self.alt_mobile_number = None
            self.alt_country_code = None
        return self


class EmergencyContactCreate(EmergencyContactBase):
    pass


class EmergencyContactUpdate(EmergencyContactBase):
    pass


class EmergencyContactResponse(BaseModel):
    id: int
    full_name: str
    relationship: str
    country_code: str
    mobile_number: str
    alt_country_code: Optional[str] = None
    alt_mobile_number: Optional[str] = None
    dial_number: str
    alt_dial_number: Optional[str] = None
    authorization_confirmed: bool
    authorization_confirmed_at: datetime
    is_primary: bool
    created_at: datetime
    updated_at: datetime


class EmergencyContactListResponse(BaseModel):
    contacts: List[EmergencyContactResponse]
    privacy_notice: str
