import os
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.responses import FileResponse, StreamingResponse
from sqlalchemy.orm import Session

from app.core.security import get_current_user
from app.database.database import get_db
from app.database.models import AudioFavorite, AudioPlayHistory, AudioTrack, User
from app.schemas.media import AudioPlayRequest, AudioTrackResponse
from app.services.audio_service import (
    AUDIO_CATEGORIES,
    ensure_audio_assets_and_seeded,
    get_audio_file_path,
)

router = APIRouter(prefix="/audio", tags=["Relaxation & Sleep Audio"])


def _serialize_track(
    track: AudioTrack,
    is_favorite: bool,
    last_played_at=None,
) -> AudioTrackResponse:
    return AudioTrackResponse(
        id=track.id,
        slug=track.slug,
        title=track.title,
        description=track.description,
        category=track.category,
        duration_seconds=track.duration_seconds,
        duration_label=track.duration_label,
        license_type=track.license_type,
        source_reference=track.source_reference,
        stream_url=f"/api/audio/stream/{track.slug}",
        tags=track.tags or [],
        is_favorite=is_favorite,
        last_played_at=last_played_at,
    )


@router.get("/categories")
def get_audio_categories():
    return AUDIO_CATEGORIES


@router.get("/tracks", response_model=List[AudioTrackResponse])
def list_audio_tracks(
    category: Optional[str] = Query(None),
    search: Optional[str] = Query(None),
    favorites_only: bool = Query(False),
    recent_only: bool = Query(False),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ensure_audio_assets_and_seeded(db)

    query = db.query(AudioTrack)
    if category and category != "all":
        query = query.filter(AudioTrack.category == category)
    tracks = query.order_by(AudioTrack.id.asc()).all()

    if search and search.strip():
        q = search.strip().lower()
        tracks = [
            t
            for t in tracks
            if q in t.title.lower()
            or q in t.description.lower()
            or any(q in str(tag).lower() for tag in (t.tags or []))
        ]

    fav_ids = {
        f.audio_id
        for f in db.query(AudioFavorite).filter(AudioFavorite.user_id == current_user.id).all()
    }
    plays = (
        db.query(AudioPlayHistory)
        .filter(AudioPlayHistory.user_id == current_user.id)
        .order_by(AudioPlayHistory.played_at.desc())
        .all()
    )
    last_played_map = {}
    for p in plays:
        if p.audio_id not in last_played_map:
            last_played_map[p.audio_id] = p.played_at

    result = []
    for t in tracks:
        is_fav = t.id in fav_ids
        lp = last_played_map.get(t.id)
        if favorites_only and not is_fav:
            continue
        if recent_only and lp is None:
            continue
        result.append(_serialize_track(t, is_fav, lp))

    if recent_only:
        result.sort(key=lambda item: item.last_played_at, reverse=True)

    return result


@router.post("/tracks/{track_id}/favorite", response_model=AudioTrackResponse)
def toggle_favorite_track(
    track_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    track = db.query(AudioTrack).filter(AudioTrack.id == track_id).first()
    if track is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Audio track not found.")

    existing = (
        db.query(AudioFavorite)
        .filter(
            AudioFavorite.user_id == current_user.id,
            AudioFavorite.audio_id == track_id,
        )
        .first()
    )
    if existing:
        db.delete(existing)
        is_fav = False
    else:
        db.add(AudioFavorite(user_id=current_user.id, audio_id=track_id))
        is_fav = True
    db.commit()

    last_play = (
        db.query(AudioPlayHistory)
        .filter(
            AudioPlayHistory.user_id == current_user.id,
            AudioPlayHistory.audio_id == track_id,
        )
        .order_by(AudioPlayHistory.played_at.desc())
        .first()
    )
    return _serialize_track(track, is_fav, last_play.played_at if last_play else None)


@router.post("/tracks/{track_id}/play", response_model=AudioTrackResponse)
def record_audio_play(
    track_id: int,
    payload: Optional[AudioPlayRequest] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    track = db.query(AudioTrack).filter(AudioTrack.id == track_id).first()
    if track is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Audio track not found.")

    play = AudioPlayHistory(
        user_id=current_user.id,
        audio_id=track_id,
        duration_listened_seconds=payload.duration_listened_seconds if payload else 0,
    )
    db.add(play)
    db.commit()
    db.refresh(play)

    is_fav = (
        db.query(AudioFavorite)
        .filter(
            AudioFavorite.user_id == current_user.id,
            AudioFavorite.audio_id == track_id,
        )
        .first()
        is not None
    )
    return _serialize_track(track, is_fav, play.played_at)


@router.get("/stream/{slug}")
def stream_audio_track(
    slug: str,
    request: Request,
    db: Session = Depends(get_db),
):
    """Stream original MindCare WAV audio with HTTP Range support for smooth seeking/looping."""
    ensure_audio_assets_and_seeded(db)
    track = db.query(AudioTrack).filter(AudioTrack.slug == slug).first()
    if track is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Audio track not found.")

    file_path = get_audio_file_path(track.slug)
    if not file_path.exists():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Audio media file not found.")

    file_size = os.path.getsize(file_path)
    range_header = request.headers.get("range")
    if not range_header:
        return FileResponse(
            path=str(file_path),
            media_type="audio/wav",
            headers={"Accept-Ranges": "bytes"},
        )

    # Parse simple bytes=start-end header
    range_val = range_header.strip().lower().replace("bytes=", "")
    parts = range_val.split("-")
    try:
        start = int(parts[0]) if parts[0] else 0
        end = int(parts[1]) if len(parts) > 1 and parts[1] else file_size - 1
    except ValueError:
        start, end = 0, file_size - 1

    start = max(0, min(start, file_size - 1))
    end = max(start, min(end, file_size - 1))
    chunk_len = end - start + 1

    def iterfile():
        with open(file_path, "rb") as f:
            f.seek(start)
            remaining = chunk_len
            while remaining > 0:
                chunk = f.read(min(65536, remaining))
                if not chunk:
                    break
                remaining -= len(chunk)
                yield chunk

    headers = {
        "Content-Range": f"bytes {start}-{end}/{file_size}",
        "Accept-Ranges": "bytes",
        "Content-Length": str(chunk_len),
    }
    return StreamingResponse(
        iterfile(),
        status_code=status.HTTP_206_PARTIAL_CONTENT,
        media_type="audio/wav",
        headers=headers,
    )
