from datetime import date, datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field, field_validator


class ReportPreviewRequest(BaseModel):
    date_from: date
    date_to: date

    @field_validator("date_to")
    @classmethod
    def check_date_range(cls, v: date, info) -> date:
        start = info.data.get("date_from")
        if start and v < start:
            raise ValueError("End date must be on or after start date.")
        return v


class ReportGenerateRequest(BaseModel):
    title: str = Field(default="Personalized Mental Well-Being & Therapy Summary", min_length=3, max_length=200)
    date_from: date
    date_to: date
    included_sections: List[str] = Field(
        default_factory=lambda: [
            "user_info",
            "concerns_triggers",
            "mood_history",
            "screenings",
            "cbt_activities",
            "journal_entries",
            "observations_topics",
        ]
    )
    main_concerns: List[str] = Field(default_factory=list)
    user_reported_triggers: List[str] = Field(default_factory=list)
    user_statements: Optional[str] = Field(None, max_length=3000)
    discussion_topics: List[str] = Field(default_factory=list)
    approved_ai_observations: List[str] = Field(default_factory=list)
    selected_mood_ids: Optional[List[int]] = None
    selected_assessment_ids: Optional[List[int]] = None
    selected_exercise_ids: Optional[List[int]] = None
    selected_journal_keys: Optional[List[str]] = None

    @field_validator("date_to")
    @classmethod
    def check_date_range(cls, v: date, info) -> date:
        start = info.data.get("date_from")
        if start and v < start:
            raise ValueError("End date must be on or after start date.")
        return v


class ReportShareRequest(BaseModel):
    therapist_id: int
    consent_confirmed: bool
    patient_note: Optional[str] = Field(None, max_length=1000)

    @field_validator("consent_confirmed")
    @classmethod
    def require_explicit_consent(cls, v: bool) -> bool:
        if not v:
            raise ValueError("Explicit consent confirmation is required before sharing a report with a therapist.")
        return v


class ReportShareResponse(BaseModel):
    id: int
    report_id: int
    therapist_id: int
    therapist_name: str
    consent_confirmed: bool
    consent_confirmed_at: datetime
    shared_at: datetime
    revoked_at: Optional[datetime] = None
    patient_note: Optional[str] = None


class TherapyReportSummaryResponse(BaseModel):
    id: int
    title: str
    date_from: date
    date_to: date
    included_sections: List[str]
    created_at: datetime
    shares: List[ReportShareResponse] = []
    report_payload: Optional[Dict[str, Any]] = None
