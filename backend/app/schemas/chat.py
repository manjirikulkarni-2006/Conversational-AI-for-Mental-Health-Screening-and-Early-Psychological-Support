from datetime import datetime
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field


class ChatMessageRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=4000)
    conversation_id: Optional[int] = None


class RAGSource(BaseModel):
    title: str
    category: str
    source: str
    excerpt: str
    relevance_score: float


class RecommendationItem(BaseModel):
    type: str  # "exercise" | "assessment"
    id: str
    title: str
    reason: str
    category: Optional[str] = None


class CrisisResource(BaseModel):
    name: str
    contact: str
    description: str
    region: str = "India"


class SafetyCheckinOption(BaseModel):
    id: str
    label: str


class SafetyInfo(BaseModel):
    triggered: bool
    level: str = "none"  # none | moderate | high | critical
    reasons: List[str] = []
    resources: List[CrisisResource] = []
    classifier_used: bool = False
    classifier_score: Optional[float] = None
    safety_mode_active: bool = False
    is_followup: bool = False
    checkin_question: Optional[str] = None
    checkin_options: List[SafetyCheckinOption] = []
    checkin_status: Optional[str] = None
    checkin_guidance: Optional[str] = None
    prepared_contact_message: Optional[str] = None


class SafetyCheckinRequest(BaseModel):
    checkin_status: Literal["safe", "unsure", "immediate_danger"]
    message_id: Optional[int] = None


class MessageResponse(BaseModel):
    id: int
    conversation_id: int
    role: str
    content: str
    is_safety_triggered: bool = False
    safety_level: str = "none"
    safety_metadata: Optional[Dict[str, Any]] = None
    sources: Optional[List[Dict[str, Any]]] = None
    recommendations: Optional[List[Dict[str, Any]]] = None
    model_used: Optional[str] = None
    created_at: datetime

    model_config = {"from_attributes": True}


class ConversationSummaryResponse(BaseModel):
    id: int
    title: str
    created_at: datetime
    updated_at: datetime
    message_count: int = 0
    last_message_preview: Optional[str] = None


class ConversationDetailResponse(BaseModel):
    id: int
    title: str
    created_at: datetime
    updated_at: datetime
    messages: List[MessageResponse]


class ChatTurnResponse(BaseModel):
    conversation_id: int
    conversation_title: str
    user_message: MessageResponse
    assistant_message: MessageResponse
    safety: SafetyInfo
    sources: List[RAGSource] = []
    recommendations: List[RecommendationItem] = []
    llm_error: Optional[str] = None


class SafetyCheckinResponse(BaseModel):
    conversation_id: int
    message: MessageResponse
    checkin_status: str
    checkin_label: str
    status_label: str
    guidance: str
    safety_mode_active: bool = True
    resources: List[CrisisResource] = []
