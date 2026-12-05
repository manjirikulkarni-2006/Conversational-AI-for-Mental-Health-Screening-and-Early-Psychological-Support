from typing import Any, Dict, List

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.security import get_current_user
from app.database.database import get_db
from app.database.models import ConversationMemory, User
from app.schemas.wellness import (
    MemoryCreateRequest,
    MemoryItemResponse,
    MemoryPreferenceUpdate,
)
from app.services.memory_service import get_or_create_consent

router = APIRouter(prefix="/memory", tags=["Conversation Memory"])


@router.get("")
def list_memories(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    consent = get_or_create_consent(db, current_user.id)
    memories = (
        db.query(ConversationMemory)
        .filter(ConversationMemory.user_id == current_user.id)
        .order_by(ConversationMemory.updated_at.desc())
        .all()
    )
    return {
        "memory_enabled": consent.memory_enabled,
        "allow_mood_context": consent.allow_mood_context,
        "allow_assessment_context": consent.allow_assessment_context,
        "memories": [MemoryItemResponse.model_validate(m) for m in memories],
    }


@router.post("", response_model=MemoryItemResponse, status_code=status.HTTP_201_CREATED)
def add_manual_memory(
    payload: MemoryCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    consent = get_or_create_consent(db, current_user.id)
    if not consent.memory_enabled:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Conversation memory is disabled in your privacy settings.",
        )
    mem = ConversationMemory(
        user_id=current_user.id,
        summary=payload.summary.strip(),
        key_concerns=[c.strip() for c in payload.key_concerns if c and c.strip()],
        approved_by_user=True,
        source_type="manual",
    )
    db.add(mem)
    db.commit()
    db.refresh(mem)
    return MemoryItemResponse.model_validate(mem)


@router.put("/preferences")
def update_memory_preferences(
    payload: MemoryPreferenceUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    consent = get_or_create_consent(db, current_user.id)
    consent.memory_enabled = payload.memory_enabled
    if payload.allow_mood_context is not None:
        consent.allow_mood_context = payload.allow_mood_context
    if payload.allow_assessment_context is not None:
        consent.allow_assessment_context = payload.allow_assessment_context
    db.commit()
    db.refresh(consent)
    return {
        "memory_enabled": consent.memory_enabled,
        "allow_mood_context": consent.allow_mood_context,
        "allow_assessment_context": consent.allow_assessment_context,
    }


@router.delete("/{memory_id}")
def delete_memory(
    memory_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    mem = (
        db.query(ConversationMemory)
        .filter(
            ConversationMemory.id == memory_id,
            ConversationMemory.user_id == current_user.id,
        )
        .first()
    )
    if mem is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Memory item not found.")

    db.delete(mem)
    db.commit()
    return {"message": "Memory deleted.", "memory_id": memory_id}
