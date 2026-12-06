import re
from datetime import date, datetime
from typing import List, Literal, Optional

from pydantic import BaseModel, Field, field_validator, model_validator

TIME_PATTERN = re.compile(r"^([01]\d|2[0-3]):([0-5]\d)$")
SessionMode = Literal["video", "audio", "in_person"]


def _validate_hhmm(value: str, field_label: str) -> str:
    cleaned = value.strip()
    if not TIME_PATTERN.match(cleaned):
        raise ValueError(f"{field_label} must be in 24-hour HH:MM format (e.g., 09:30 or 14:00).")
    return cleaned


def _time_to_minutes(hhmm: str) -> int:
    hours, minutes = map(int, hhmm.split(":"))
    return hours * 60 + minutes


class AppointmentTherapistSummary(BaseModel):
    therapist_id: int
    full_name: str
    qualifications: str
    specializations: List[str]
    professional_description: str
    verification_status: str
    availability: Optional[str] = None
    share_contact_number: bool = False
    professional_phone: Optional[str] = None
    is_accepting_patients: bool = True
    connection_status: str = "none"
    upcoming_available_slots_count: int = 0
    next_available_date: Optional[date] = None


class AppointmentSlotCreate(BaseModel):
    slot_date: date
    start_time: str = Field(..., min_length=5, max_length=5)
    end_time: str = Field(..., min_length=5, max_length=5)
    session_mode: SessionMode = "video"
    notes: Optional[str] = Field(None, max_length=300)

    @field_validator("start_time")
    @classmethod
    def check_start_time(cls, v: str) -> str:
        return _validate_hhmm(v, "Start time")

    @field_validator("end_time")
    @classmethod
    def check_end_time(cls, v: str) -> str:
        return _validate_hhmm(v, "End time")

    @field_validator("notes")
    @classmethod
    def clean_notes(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        cleaned = v.strip()
        return cleaned or None

    @model_validator(mode="after")
    def validate_range(self):
        start_mins = _time_to_minutes(self.start_time)
        end_mins = _time_to_minutes(self.end_time)
        if end_mins <= start_mins:
            raise ValueError("End time must be after start time.")
        if end_mins - start_mins < 15:
            raise ValueError("Appointment slot must be at least 15 minutes long.")
        if end_mins - start_mins > 240:
            raise ValueError("Appointment slot cannot exceed 4 hours.")
        return self


class AppointmentSlotBatchCreate(BaseModel):
    start_date: date
    end_date: date
    start_time: str = Field(..., min_length=5, max_length=5)
    end_time: str = Field(..., min_length=5, max_length=5)
    slot_duration_minutes: int = Field(50, ge=15, le=180)
    break_minutes: int = Field(10, ge=0, le=60)
    session_mode: SessionMode = "video"
    weekdays_only: bool = True
    notes: Optional[str] = Field(None, max_length=300)

    @field_validator("start_time")
    @classmethod
    def check_start_time(cls, v: str) -> str:
        return _validate_hhmm(v, "Start time")

    @field_validator("end_time")
    @classmethod
    def check_end_time(cls, v: str) -> str:
        return _validate_hhmm(v, "End time")

    @field_validator("notes")
    @classmethod
    def clean_notes(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        cleaned = v.strip()
        return cleaned or None

    @model_validator(mode="after")
    def validate_batch(self):
        if self.end_date < self.start_date:
            raise ValueError("End date cannot be earlier than start date.")
        if (self.end_date - self.start_date).days > 30:
            raise ValueError("Batch generation is limited to a 31-day window at a time.")
        start_mins = _time_to_minutes(self.start_time)
        end_mins = _time_to_minutes(self.end_time)
        if end_mins <= start_mins:
            raise ValueError("Daily end time must be after daily start time.")
        if end_mins - start_mins < self.slot_duration_minutes:
            raise ValueError("Daily time window is shorter than the selected slot duration.")
        return self


class AppointmentSlotUpdate(BaseModel):
    status: Optional[Literal["available", "blocked"]] = None
    session_mode: Optional[SessionMode] = None
    notes: Optional[str] = Field(None, max_length=300)

    @field_validator("notes")
    @classmethod
    def clean_notes(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        cleaned = v.strip()
        return cleaned or None


class AppointmentSlotResponse(BaseModel):
    id: int
    therapist_id: int
    slot_date: date
    start_time: str
    end_time: str
    session_mode: str
    notes: Optional[str] = None
    status: str
    is_past: bool = False
    booked_patient_name: Optional[str] = None
    booked_appointment_id: Optional[int] = None
    booked_reference: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class AvailableDateSummary(BaseModel):
    slot_date: date
    available_count: int


class TherapistAvailabilityResponse(BaseModel):
    therapist: AppointmentTherapistSummary
    available_dates: List[AvailableDateSummary]
    slots: List[AppointmentSlotResponse]


class AppointmentBookRequest(BaseModel):
    slot_id: int = Field(..., ge=1)
    reason: Optional[str] = Field(None, max_length=500)

    @field_validator("reason")
    @classmethod
    def clean_reason(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        cleaned = v.strip()
        return cleaned or None


class AppointmentCancelRequest(BaseModel):
    cancellation_reason: Optional[str] = Field(None, max_length=500)

    @field_validator("cancellation_reason")
    @classmethod
    def clean_reason(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        cleaned = v.strip()
        return cleaned or None


class AppointmentRescheduleRequest(BaseModel):
    new_slot_id: int = Field(..., ge=1)
    reason: Optional[str] = Field(None, max_length=500)

    @field_validator("reason")
    @classmethod
    def clean_reason(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        cleaned = v.strip()
        return cleaned or None


class TherapistAppointmentStatusRequest(BaseModel):
    action: Literal["complete", "cancel"]
    reason: Optional[str] = Field(None, max_length=500)
    block_slot: bool = False

    @field_validator("reason")
    @classmethod
    def clean_reason(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        cleaned = v.strip()
        return cleaned or None


class AppointmentResponse(BaseModel):
    id: int
    booking_reference: str
    patient_id: int
    patient_name: str
    therapist_id: int
    therapist_name: str
    therapist_qualifications: str
    therapist_specializations: List[str]
    slot_id: Optional[int] = None
    appointment_date: date
    start_time: str
    end_time: str
    session_mode: str
    status: str
    is_upcoming: bool
    reason: Optional[str] = None
    cancellation_reason: Optional[str] = None
    cancelled_by_role: Optional[str] = None
    cancelled_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    booked_at: datetime
    updated_at: datetime


class AppointmentBookingConfirmation(BaseModel):
    message: str
    appointment: AppointmentResponse


class AppointmentListResponse(BaseModel):
    upcoming: List[AppointmentResponse]
    previous: List[AppointmentResponse]
    counts: dict
