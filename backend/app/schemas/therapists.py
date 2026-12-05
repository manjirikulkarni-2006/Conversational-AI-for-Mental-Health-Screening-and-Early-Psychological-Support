from datetime import datetime
from typing import List, Literal, Optional

from pydantic import BaseModel, Field, field_validator


class TherapistProfileUpdate(BaseModel):
    qualifications: Optional[str] = Field(None, max_length=255)
    specializations: Optional[List[str]] = None
    bio: Optional[str] = Field(None, max_length=3000)
    license_number: Optional[str] = Field(None, max_length=100)
    issuing_authority: Optional[str] = Field(None, max_length=150)
    years_experience: Optional[int] = Field(None, ge=0, le=70)
    languages: Optional[List[str]] = None
    availability_status: Optional[Literal["available", "busy", "offline"]] = None
    availability_hours: Optional[str] = Field(None, max_length=200)
    contact_country_code: Optional[str] = Field(None, max_length=12)
    contact_phone: Optional[str] = Field(None, max_length=30)
    contact_visibility: Optional[Literal["hidden", "connected_patients", "public"]] = None
    is_accepting_patients: Optional[bool] = None


class TherapistVerificationSubmitRequest(BaseModel):
    qualifications: str = Field(..., min_length=2, max_length=255)
    license_number: str = Field(..., min_length=3, max_length=100)
    issuing_authority: str = Field(..., min_length=2, max_length=150)
    verification_notes: Optional[str] = Field(None, max_length=500)


class TherapistPublicResponse(BaseModel):
    user_id: int
    full_name: str
    qualifications: str
    specializations: List[str]
    bio: str
    years_experience: int
    languages: List[str]
    verification_status: str
    availability_status: str
    availability_hours: str
    is_accepting_patients: bool
    contact_visible: bool
    contact_country_code: Optional[str] = None
    contact_phone: Optional[str] = None
    connection_id: Optional[int] = None
    connection_status: Optional[str] = None


class ConnectionRequestCreate(BaseModel):
    therapist_id: int
    request_note: Optional[str] = Field(None, max_length=1000)
    share_screening_summary: bool = False
    share_mood_summary: bool = False


class ConnectionPermissionsUpdate(BaseModel):
    share_screening_summary: Optional[bool] = None
    share_mood_summary: Optional[bool] = None
    status: Optional[Literal["ended"]] = None


class ConnectionRespondRequest(BaseModel):
    action: Literal["accept", "reject"]


class TherapistMessageCreate(BaseModel):
    content: str = Field(..., min_length=1, max_length=4000)

    @field_validator("content")
    @classmethod
    def strip_content(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("Message cannot be empty.")
        return cleaned


class TherapistMessageResponse(BaseModel):
    id: int
    connection_id: int
    sender_id: int
    sender_name: str
    sender_role: str
    recipient_id: int
    content: str
    is_read: bool
    read_at: Optional[datetime] = None
    created_at: datetime


class AppointmentCreateRequest(BaseModel):
    preferred_datetime: str = Field(..., min_length=3, max_length=120)
    appointment_type: Literal["video", "phone", "in_person"] = "video"
    notes: Optional[str] = Field(None, max_length=1000)


class AppointmentUpdateRequest(BaseModel):
    status: Literal["confirmed", "declined", "cancelled"]
    therapist_response_note: Optional[str] = Field(None, max_length=1000)


class AppointmentResponse(BaseModel):
    id: int
    connection_id: int
    patient_id: int
    patient_name: str
    therapist_id: int
    therapist_name: str
    preferred_datetime: str
    appointment_type: str
    notes: Optional[str] = None
    status: str
    therapist_response_note: Optional[str] = None
    created_at: datetime
    updated_at: datetime
