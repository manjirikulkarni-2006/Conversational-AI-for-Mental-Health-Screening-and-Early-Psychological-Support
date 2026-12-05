from datetime import date, datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class ExerciseCatalogItem(BaseModel):
    id: str
    category: str
    title: str
    description: str
    estimated_minutes: int
    instructions: List[str]
    fields: List[Dict[str, Any]]


class ExerciseSessionCreateRequest(BaseModel):
    exercise_id: str = Field(..., min_length=1, max_length=80)
    session_data: Dict[str, Any] = Field(default_factory=dict)
    status: str = Field(default="in_progress", pattern="^(in_progress|completed)$")
    duration_seconds: Optional[int] = Field(None, ge=0)
    planned_date: Optional[date] = None


class ExerciseSessionUpdateRequest(BaseModel):
    session_data: Optional[Dict[str, Any]] = None
    status: Optional[str] = Field(None, pattern="^(in_progress|completed)$")
    duration_seconds: Optional[int] = Field(None, ge=0)
    helpfulness_rating: Optional[int] = Field(None, ge=1, le=5)
    mood_before: Optional[int] = Field(None, ge=1, le=10)
    mood_after: Optional[int] = Field(None, ge=1, le=10)
    feedback_notes: Optional[str] = Field(None, max_length=1000)


class ExerciseSessionResponse(BaseModel):
    id: int
    exercise_id: str
    category: str
    title: str
    status: str
    duration_seconds: Optional[int] = None
    session_data: Dict[str, Any]
    started_at: datetime
    completed_at: Optional[datetime] = None
    updated_at: datetime

    model_config = {"from_attributes": True}


class ActivityPlanUpdateRequest(BaseModel):
    status: str = Field(..., pattern="^(planned|completed|skipped)$")


class ActivityPlanResponse(BaseModel):
    id: int
    exercise_session_id: Optional[int] = None
    activity_name: str
    goal_description: Optional[str] = None
    planned_date: Optional[date] = None
    status: str
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class MoodCreateRequest(BaseModel):
    mood_label: str = Field(..., min_length=1, max_length=50)
    mood_score: int = Field(..., ge=1, le=10)
    energy_level: Optional[int] = Field(None, ge=1, le=10)
    journal_text: Optional[str] = Field(None, max_length=3000)
    triggers: List[str] = Field(default_factory=list)
    recorded_at: Optional[datetime] = None


class MoodEntryResponse(BaseModel):
    id: int
    mood_label: str
    mood_score: int
    energy_level: Optional[int] = None
    journal_text: Optional[str] = None
    triggers: List[str]
    recorded_at: datetime
    created_at: datetime

    model_config = {"from_attributes": True}


class MemoryPreferenceUpdate(BaseModel):
    memory_enabled: bool
    allow_mood_context: Optional[bool] = None
    allow_assessment_context: Optional[bool] = None


class MemoryItemResponse(BaseModel):
    id: int
    conversation_id: Optional[int] = None
    summary: str
    key_concerns: List[str]
    approved_by_user: bool
    source_type: str
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class MemoryCreateRequest(BaseModel):
    summary: str = Field(..., min_length=3, max_length=1000)
    key_concerns: List[str] = Field(default_factory=list)
