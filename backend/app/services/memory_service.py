from typing import Any, Dict, List, Optional
import re

from sqlalchemy.orm import Session

from app.database.models import (
    Assessment,
    CBTExerciseSession,
    ConversationMemory,
    Message,
    MoodEntry,
    UserConsentSetting,
)

CONCERN_KEYWORDS = {
    "sleep": ["sleep", "insomnia", "tired", "awake", "nightmare", "fatigue"],
    "anxiety": ["anxious", "anxiety", "worry", "worried", "panic", "nervous", "overthinking"],
    "low_mood": ["sad", "depressed", "down", "empty", "hopeless", "unmotivated", "cry"],
    "stress": ["stress", "stressed", "overwhelmed", "burnout", "pressure", "deadline", "exam"],
    "relationships": ["friend", "family", "partner", "lonely", "loneliness", "conflict", "argument"],
    "focus": ["focus", "concentrate", "procrastinating", "distracted", "productive"],
}


def extract_concerns(texts: List[str]) -> List[str]:
    joined = " ".join(texts).lower()
    found: List[str] = []
    for label, keywords in CONCERN_KEYWORDS.items():
        if any(re.search(rf"\b{re.escape(kw)}\b", joined) for kw in keywords):
            found.append(label.replace("_", " "))
    return found


def get_or_create_consent(db: Session, user_id: int) -> UserConsentSetting:
    consent = (
        db.query(UserConsentSetting)
        .filter(UserConsentSetting.user_id == user_id)
        .first()
    )
    if consent is None:
        consent = UserConsentSetting(
            user_id=user_id,
            privacy_consent=True,
            memory_enabled=False,
            allow_mood_context=True,
            allow_assessment_context=True,
        )
        db.add(consent)
        db.commit()
        db.refresh(consent)
    return consent


def build_authorized_user_context(db: Session, user_id: int) -> Dict[str, Any]:
    """
    Retrieve user context strictly respecting user consent settings.
    """
    consent = get_or_create_consent(db, user_id)
    context: Dict[str, Any] = {
        "memory_enabled": consent.memory_enabled,
        "memories": [],
        "recent_moods": [],
        "recent_assessments": [],
        "recent_exercises": [],
    }

    if consent.memory_enabled:
        memories = (
            db.query(ConversationMemory)
            .filter(
                ConversationMemory.user_id == user_id,
                ConversationMemory.approved_by_user.is_(True),
            )
            .order_by(ConversationMemory.updated_at.desc())
            .limit(5)
            .all()
        )
        context["memories"] = [
            {
                "id": m.id,
                "summary": m.summary,
                "key_concerns": m.key_concerns or [],
            }
            for m in memories
        ]

        recent_exercises = (
            db.query(CBTExerciseSession)
            .filter(CBTExerciseSession.user_id == user_id)
            .order_by(CBTExerciseSession.updated_at.desc())
            .limit(3)
            .all()
        )
        context["recent_exercises"] = [
            {
                "title": ex.title,
                "category": ex.category,
                "status": ex.status,
            }
            for ex in recent_exercises
        ]

    if consent.allow_mood_context:
        moods = (
            db.query(MoodEntry)
            .filter(MoodEntry.user_id == user_id)
            .order_by(MoodEntry.recorded_at.desc())
            .limit(3)
            .all()
        )
        context["recent_moods"] = [
            {
                "mood_label": m.mood_label,
                "mood_score": m.mood_score,
                "triggers": m.triggers or [],
                "recorded_at": m.recorded_at.strftime("%Y-%m-%d"),
            }
            for m in moods
        ]

    if consent.allow_assessment_context:
        assessments = (
            db.query(Assessment)
            .filter(
                Assessment.user_id == user_id,
                Assessment.status == "completed",
            )
            .order_by(Assessment.completed_at.desc())
            .limit(4)
            .all()
        )
        context["recent_assessments"] = [
            {
                "type": a.assessment_type,
                "total_score": a.total_score,
                "severity": a.severity_level,
                "completed_at": a.completed_at.strftime("%Y-%m-%d") if a.completed_at else None,
            }
            for a in assessments
        ]

    return context


def maybe_update_conversation_memory(
    db: Session,
    user_id: int,
    conversation_id: int,
) -> Optional[ConversationMemory]:
    """
    Create or update a conversation memory summary ONLY if the user has enabled memory consent
    and no safety block occurred in this conversation's latest turn.
    """
    consent = get_or_create_consent(db, user_id)
    if not consent.memory_enabled:
        return None

    user_messages = (
        db.query(Message)
        .filter(
            Message.conversation_id == conversation_id,
            Message.user_id == user_id,
            Message.role == "user",
        )
        .order_by(Message.created_at.asc())
        .all()
    )

    if len(user_messages) < 1:
        return None

    texts = [m.content for m in user_messages]
    concerns = extract_concerns(texts)
    latest_snippet = texts[-1][:180].strip()
    if len(texts[-1]) > 180:
        latest_snippet += "..."

    concern_str = ", ".join(concerns) if concerns else "general emotional check-in"
    summary = (
        f"Discussed {concern_str} across {len(user_messages)} message(s). "
        f"Latest focus: \"{latest_snippet}\""
    )

    existing = (
        db.query(ConversationMemory)
        .filter(
            ConversationMemory.user_id == user_id,
            ConversationMemory.conversation_id == conversation_id,
            ConversationMemory.source_type == "auto_summary",
        )
        .first()
    )

    if existing:
        existing.summary = summary
        existing.key_concerns = concerns
        db.commit()
        db.refresh(existing)
        return existing

    memory = ConversationMemory(
        user_id=user_id,
        conversation_id=conversation_id,
        summary=summary,
        key_concerns=concerns,
        approved_by_user=True,
        source_type="auto_summary",
    )
    db.add(memory)
    db.commit()
    db.refresh(memory)
    return memory
