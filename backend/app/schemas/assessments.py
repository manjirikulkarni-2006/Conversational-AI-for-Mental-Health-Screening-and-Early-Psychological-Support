from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class AssessmentStartRequest(BaseModel):
    assessment_type: str = Field(..., pattern="^(PHQ-9|GAD-7)$")


class AssessmentAnswerRequest(BaseModel):
    question_index: int = Field(..., ge=0, le=8)
    response_value: int = Field(..., ge=0, le=3)


class AssessmentQuestionItem(BaseModel):
    index: int
    text: str
    options: List[Dict[str, Any]]


class AssessmentResponseItem(BaseModel):
    id: int
    question_index: int
    question_text: str
    response_value: int
    response_label: str
    updated_at: datetime

    model_config = {"from_attributes": True}


class AssessmentDetailResponse(BaseModel):
    id: int
    assessment_type: str
    status: str
    total_score: Optional[int] = None
    severity_level: Optional[str] = None
    interpretation: Optional[str] = None
    item9_flagged: bool = False
    started_at: datetime
    completed_at: Optional[datetime] = None
    timeframe_prompt: str
    disclaimer: str
    questions: List[AssessmentQuestionItem]
    responses: List[AssessmentResponseItem]
    safety_alert: Optional[Dict[str, Any]] = None


class AssessmentSummaryResponse(BaseModel):
    id: int
    assessment_type: str
    status: str
    total_score: Optional[int] = None
    severity_level: Optional[str] = None
    interpretation: Optional[str] = None
    item9_flagged: bool = False
    started_at: datetime
    completed_at: Optional[datetime] = None

    model_config = {"from_attributes": True}
