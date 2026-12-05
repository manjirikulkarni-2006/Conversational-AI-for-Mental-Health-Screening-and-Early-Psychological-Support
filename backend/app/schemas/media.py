from datetime import datetime
from typing import List, Literal, Optional

from pydantic import BaseModel, Field


class VideoResourceResponse(BaseModel):
    id: int
    youtube_id: str
    title: str
    channel_name: str
    description: str
    category: str
    duration_seconds: Optional[int] = None
    duration_label: str
    thumbnail_url: str
    watch_url: str
    embed_url: str
    source_type: str
    tags: List[str] = []
    is_saved: bool = False
    watched_at: Optional[datetime] = None
    watch_count: int = 0
    feedback: Optional[str] = None


class VideoSearchResponse(BaseModel):
    youtube_api_configured: bool
    source_used: str
    api_notice: Optional[str] = None
    videos: List[VideoResourceResponse]


class VideoFeedbackRequest(BaseModel):
    feedback: Optional[Literal["helpful", "not_helpful"]] = None


class AudioTrackResponse(BaseModel):
    id: int
    slug: str
    title: str
    description: str
    category: str
    duration_seconds: int
    duration_label: str
    license_type: str
    source_reference: str
    stream_url: str
    tags: List[str] = []
    is_favorite: bool = False
    last_played_at: Optional[datetime] = None


class AudioPlayRequest(BaseModel):
    duration_listened_seconds: int = Field(default=0, ge=0, le=86400)
