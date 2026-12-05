from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import get_current_user
from app.database.database import get_db
from app.database.models import User, UserVideoInteraction, VideoResource
from app.schemas.media import (
    VideoFeedbackRequest,
    VideoResourceResponse,
    VideoSearchResponse,
)
from app.services.youtube_service import (
    VIDEO_CATEGORIES,
    ensure_curated_videos_seeded,
    search_youtube_api,
)

router = APIRouter(prefix="/videos", tags=["Explore Videos"])


def _serialize_video(video: VideoResource, interaction: Optional[UserVideoInteraction]) -> VideoResourceResponse:
    return VideoResourceResponse(
        id=video.id,
        youtube_id=video.youtube_id,
        title=video.title,
        channel_name=video.channel_name,
        description=video.description,
        category=video.category,
        duration_seconds=video.duration_seconds,
        duration_label=video.duration_label,
        thumbnail_url=video.thumbnail_url,
        watch_url=video.watch_url,
        embed_url=video.embed_url,
        source_type=video.source_type,
        tags=video.tags or [],
        is_saved=interaction.is_saved if interaction else False,
        watched_at=interaction.watched_at if interaction else None,
        watch_count=interaction.watch_count if interaction else 0,
        feedback=interaction.feedback if interaction else None,
    )


@router.get("/categories")
def get_video_categories():
    return VIDEO_CATEGORIES


@router.get("", response_model=VideoSearchResponse)
async def list_videos(
    category: Optional[str] = Query(None),
    search: Optional[str] = Query(None),
    saved_only: bool = Query(False),
    watched_only: bool = Query(False),
    use_youtube_api: bool = Query(False),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ensure_curated_videos_seeded(db)
    settings = get_settings()
    api_configured = bool(settings.YOUTUBE_API_KEY.strip())
    source_used = "curated"
    api_notice: Optional[str] = None

    if use_youtube_api and search and search.strip():
        api_results, notice = await search_youtube_api(
            db, search.strip(), category=category or "emotional_regulation", max_results=6
        )
        if api_results:
            source_used = "youtube_api"
        api_notice = notice
    elif not api_configured:
        api_notice = "Using verified curated self-help videos (YouTube Data API v3 key not configured)."

    query = db.query(VideoResource)
    if category and category != "all":
        query = query.filter(VideoResource.category == category)

    all_videos = query.order_by(VideoResource.id.asc()).all()

    if search and search.strip():
        q_lower = search.strip().lower()
        all_videos = [
            v
            for v in all_videos
            if q_lower in v.title.lower()
            or q_lower in v.channel_name.lower()
            or q_lower in v.description.lower()
            or any(q_lower in str(t).lower() for t in (v.tags or []))
        ]

    interactions = (
        db.query(UserVideoInteraction)
        .filter(UserVideoInteraction.user_id == current_user.id)
        .all()
    )
    inter_map = {i.video_id: i for i in interactions}

    serialized = []
    for v in all_videos:
        inter = inter_map.get(v.id)
        if saved_only and not (inter and inter.is_saved):
            continue
        if watched_only and not (inter and inter.watch_count > 0):
            continue
        serialized.append(_serialize_video(v, inter))

    if watched_only:
        serialized.sort(key=lambda item: item.watched_at or datetime.min.replace(tzinfo=timezone.utc), reverse=True)

    return VideoSearchResponse(
        youtube_api_configured=api_configured,
        source_used=source_used,
        api_notice=api_notice,
        videos=serialized,
    )


def _get_or_create_interaction(db: Session, user_id: int, video_id: int) -> UserVideoInteraction:
    video = db.query(VideoResource).filter(VideoResource.id == video_id).first()
    if video is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Video not found.")
    inter = (
        db.query(UserVideoInteraction)
        .filter(
            UserVideoInteraction.user_id == user_id,
            UserVideoInteraction.video_id == video_id,
        )
        .first()
    )
    if inter is None:
        inter = UserVideoInteraction(user_id=user_id, video_id=video_id)
        db.add(inter)
        db.flush()
    return inter


@router.post("/{video_id}/save", response_model=VideoResourceResponse)
def toggle_save_video(
    video_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    inter = _get_or_create_interaction(db, current_user.id, video_id)
    inter.is_saved = not inter.is_saved
    db.commit()
    db.refresh(inter)
    video = db.query(VideoResource).filter(VideoResource.id == video_id).first()
    return _serialize_video(video, inter)


@router.post("/{video_id}/watch", response_model=VideoResourceResponse)
def mark_video_watched(
    video_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    inter = _get_or_create_interaction(db, current_user.id, video_id)
    inter.watched_at = datetime.now(timezone.utc)
    inter.watch_count = (inter.watch_count or 0) + 1
    db.commit()
    db.refresh(inter)
    video = db.query(VideoResource).filter(VideoResource.id == video_id).first()
    return _serialize_video(video, inter)


@router.post("/{video_id}/feedback", response_model=VideoResourceResponse)
def set_video_feedback(
    video_id: int,
    payload: VideoFeedbackRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    inter = _get_or_create_interaction(db, current_user.id, video_id)
    inter.feedback = payload.feedback
    db.commit()
    db.refresh(inter)
    video = db.query(VideoResource).filter(VideoResource.id == video_id).first()
    return _serialize_video(video, inter)
