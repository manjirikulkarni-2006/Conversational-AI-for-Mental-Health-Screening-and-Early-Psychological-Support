from datetime import datetime, timedelta, timezone
from typing import List, Optional

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.security import get_current_user
from app.database.database import get_db
from app.database.models import MoodEntry, User
from app.schemas.wellness import MoodCreateRequest, MoodEntryResponse

router = APIRouter(prefix="/mood", tags=["Mood Tracking"])


@router.post("", response_model=MoodEntryResponse, status_code=status.HTTP_201_CREATED)
def log_mood(
    payload: MoodCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    cleaned_triggers = [t.strip() for t in payload.triggers if t and t.strip()]
    entry = MoodEntry(
        user_id=current_user.id,
        mood_label=payload.mood_label.strip(),
        mood_score=payload.mood_score,
        energy_level=payload.energy_level,
        journal_text=payload.journal_text.strip() if payload.journal_text else None,
        triggers=cleaned_triggers,
        recorded_at=payload.recorded_at or datetime.now(timezone.utc),
    )
    db.add(entry)
    db.commit()
    db.refresh(entry)
    return MoodEntryResponse.model_validate(entry)


@router.get("/history", response_model=List[MoodEntryResponse])
def get_mood_history(
    days: Optional[int] = Query(None, ge=1, le=365),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = db.query(MoodEntry).filter(MoodEntry.user_id == current_user.id)
    if days is not None:
        cutoff = datetime.now(timezone.utc) - timedelta(days=days)
        query = query.filter(MoodEntry.recorded_at >= cutoff)
    entries = query.order_by(MoodEntry.recorded_at.desc()).all()
    return [MoodEntryResponse.model_validate(e) for e in entries]
