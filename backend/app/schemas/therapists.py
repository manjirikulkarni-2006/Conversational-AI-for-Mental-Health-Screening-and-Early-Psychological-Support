from datetime import datetime
from typing import List, Literal, Optional

from pydantic import BaseModel, Field, field_validator, model_validator

from app.schemas.emergency_contacts import normalize_country_code, normalize_phone_number


class TherapistProfileUpdate(BaseModel):
    full_name: Optional[str] = Field(None, min_length=2, max_length=150)
    qualifications: str = Field(..., min_length=2, max_length=300)
    specializations: List[str] = Field(default_factory=list)
    professional_description: str = Field(..., min_length=10, max_length=2000)
    license_number: Optional[str] = Field(None, max_length=100)
    availability: Optional[str] = Field(None, max_length=300)
    professional_phone_country_code: Optional[str] = Field(None, max_length=10)
    professional_phone_number: Optional[str] = Field(None, max_length=25)
    share_contact_number: bool = False
    is_accepting_patients: bool = True

    @field_validator("qualifications", "professional_description")
    @classmethod
    def clean_required_text(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("Field cannot be blank.")
        return cleaned

    @field_validator("specializations")
    @classmethod
    def clean_specializations(cls, v: List[str]) -> List[str]:
        cleaned = [item.strip() for item in v if item and item.strip()]
        return list(dict.fromkeys(cleaned))[:15]

    @field_validator("license_number", "availability")
    @classmethod
    def clean_optional_text(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        cleaned = v.strip()
        return cleaned or None

    @model_validator(mode="after")
    def validate_phone(self):
        num = normalize_phone_number(self.professional_phone_number, "Professional contact number")
        if num:
            cc = normalize_country_code(self.professional_phone_country_code or "+91")
            self.professional_phone_number = num
            self.professional_phone_country_code = cc
        else:
            self.professional_phone_number = None
            self.professional_phone_country_code = None
            if self.share_contact_number:
                raise ValueError(
                    "Please enter a valid professional contact number before enabling contact sharing."
                )
        return self


class TherapistPublicSummary(BaseModel):
    therapist_id: int
    full_name: str
    qualifications: str
    specializations: List[str]
    professional_description: str
    verification_status: str
    availability: Optional[str] = None
    share_contact_number: bool
    professional_phone: Optional[str] = None
    is_accepting_patients: bool
    connection_status: str = "none"  # none | pending | accepted | rejected
    connection_id: Optional[int] = None


class TherapistOwnProfileResponse(BaseModel):
    therapist_id: int
    full_name: str
    email: str
    qualifications: str
    specializations: List[str]
    professional_description: str
    license_number: Optional[str] = None
    verification_status: str
    availability: Optional[str] = None
    professional_phone_country_code: Optional[str] = None
    professional_phone_number: Optional[str] = None
    share_contact_number: bool
    is_accepting_patients: bool
    updated_at: datetime


class ConnectionRequestCreate(BaseModel):
    therapist_id: int = Field(..., ge=1)
    request_note: Optional[str] = Field(None, max_length=1000)
    share_full_report: bool = False

    @field_validator("request_note")
    @classmethod
    def clean_note(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        cleaned = v.strip()
        return cleaned or None


class ConnectionRespondRequest(BaseModel):
    action: Literal["accept", "reject"]
    response_note: Optional[str] = Field(None, max_length=1000)

    @field_validator("response_note")
    @classmethod
    def clean_note(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        cleaned = v.strip()
        return cleaned or None


class ConnectionConsentUpdate(BaseModel):
    share_assessments: Optional[bool] = None
    share_mood_summary: Optional[bool] = None
    share_full_report: Optional[bool] = None


class PatientConnectionItem(BaseModel):
    connection_id: int
    status: str
    request_note: Optional[str] = None
    response_note: Optional[str] = None
    requested_at: datetime
    responded_at: Optional[datetime] = None
    share_assessments: bool
    share_mood_summary: bool
    share_full_report: bool = False
    unread_count: int = 0
    last_message_at: Optional[datetime] = None
    last_message_preview: Optional[str] = None
    therapist: TherapistPublicSummary


class TherapistMessageCreate(BaseModel):
    content: str = Field(..., min_length=1, max_length=4000)

    @field_validator("content")
    @classmethod
    def clean_content(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("Message cannot be empty.")
        return cleaned


class TherapistMessageResponse(BaseModel):
    id: int
    connection_id: int
    sender_id: int
    sender_role: str
    sender_name: str
    recipient_id: int
    content: str
    is_read: bool
    read_at: Optional[datetime] = None
    created_at: datetime
