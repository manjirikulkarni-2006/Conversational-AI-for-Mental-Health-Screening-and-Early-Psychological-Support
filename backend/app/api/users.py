from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.security import get_current_user
from app.database.database import get_db
from app.database.models import (
    ActivityPlan,
    Assessment,
    CBTExerciseSession,
    Conversation,
    ConversationMemory,
    MoodEntry,
    TherapistConnection,
    EmergencyContact,
    User,
    UserConsentSetting,
    UserPreference,
)
from app.schemas.auth import (
    UserPreferencesResponse,
    UserPreferencesUpdate,
    UserProfileUpdate,
    UserResponse,
)

router = APIRouter(prefix="/users", tags=["Users & Privacy"])


def _ensure_prefs_and_consent(db: Session, user_id: int):
    prefs = db.query(UserPreference).filter(UserPreference.user_id == user_id).first()
    if prefs is None:
        prefs = UserPreference(user_id=user_id)
        db.add(prefs)
    consent = db.query(UserConsentSetting).filter(UserConsentSetting.user_id == user_id).first()
    if consent is None:
        consent = UserConsentSetting(
            user_id=user_id,
            privacy_consent=True,
            privacy_consent_at=datetime.now(timezone.utc),
            memory_enabled=False,
        )
        db.add(consent)
    db.commit()
    db.refresh(prefs)
    db.refresh(consent)
    return prefs, consent


@router.get("/profile", response_model=UserResponse)
def get_profile(current_user: User = Depends(get_current_user)):
    return UserResponse.model_validate(current_user)


@router.put("/profile", response_model=UserResponse)
def update_profile(
    payload: UserProfileUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if payload.full_name is not None:
        cleaned = payload.full_name.strip()
        if len(cleaned) < 2:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Full name must be at least 2 characters.",
            )
        current_user.full_name = cleaned

    if payload.email is not None:
        normalized_email = payload.email.strip().lower()
        if normalized_email != current_user.email:
            conflict = db.query(User).filter(User.email == normalized_email).first()
            if conflict:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="That email address is already registered.",
                )
            current_user.email = normalized_email

    db.commit()
    db.refresh(current_user)
    return UserResponse.model_validate(current_user)


@router.get("/preferences", response_model=UserPreferencesResponse)
def get_preferences(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    prefs, consent = _ensure_prefs_and_consent(db, current_user.id)
    return UserPreferencesResponse(
        preferred_language=prefs.preferred_language,
        theme_tone=prefs.theme_tone,
        check_in_frequency=prefs.check_in_frequency,
        daily_reminder_enabled=prefs.daily_reminder_enabled,
        show_rag_sources=prefs.show_rag_sources,
        memory_enabled=consent.memory_enabled,
        allow_mood_context=consent.allow_mood_context,
        allow_assessment_context=consent.allow_assessment_context,
        privacy_consent=consent.privacy_consent,
        privacy_consent_at=consent.privacy_consent_at,
    )


@router.put("/preferences", response_model=UserPreferencesResponse)
def update_preferences(
    payload: UserPreferencesUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    prefs, consent = _ensure_prefs_and_consent(db, current_user.id)

    for field in [
        "preferred_language",
        "theme_tone",
        "check_in_frequency",
        "daily_reminder_enabled",
        "show_rag_sources",
    ]:
        val = getattr(payload, field)
        if val is not None:
            setattr(prefs, field, val)

    for field in ["memory_enabled", "allow_mood_context", "allow_assessment_context"]:
        val = getattr(payload, field)
        if val is not None:
            setattr(consent, field, val)

    db.commit()
    db.refresh(prefs)
    db.refresh(consent)
    return UserPreferencesResponse(
        preferred_language=prefs.preferred_language,
        theme_tone=prefs.theme_tone,
        check_in_frequency=prefs.check_in_frequency,
        daily_reminder_enabled=prefs.daily_reminder_enabled,
        show_rag_sources=prefs.show_rag_sources,
        memory_enabled=consent.memory_enabled,
        allow_mood_context=consent.allow_mood_context,
        allow_assessment_context=consent.allow_assessment_context,
        privacy_consent=consent.privacy_consent,
        privacy_consent_at=consent.privacy_consent_at,
    )


@router.get("/export")
def export_user_data(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Export all user-owned data in JSON format for transparency and portability."""
    prefs, consent = _ensure_prefs_and_consent(db, current_user.id)
    conversations = (
        db.query(Conversation)
        .filter(Conversation.user_id == current_user.id)
        .order_by(Conversation.created_at.asc())
        .all()
    )
    moods = (
        db.query(MoodEntry)
        .filter(MoodEntry.user_id == current_user.id)
        .order_by(MoodEntry.recorded_at.asc())
        .all()
    )
    assessments = (
        db.query(Assessment)
        .filter(Assessment.user_id == current_user.id)
        .order_by(Assessment.started_at.asc())
        .all()
    )
    exercises = (
        db.query(CBTExerciseSession)
        .filter(CBTExerciseSession.user_id == current_user.id)
        .order_by(CBTExerciseSession.started_at.asc())
        .all()
    )
    plans = (
        db.query(ActivityPlan)
        .filter(ActivityPlan.user_id == current_user.id)
        .order_by(ActivityPlan.created_at.asc())
        .all()
    )
    memories = (
        db.query(ConversationMemory)
        .filter(ConversationMemory.user_id == current_user.id)
        .order_by(ConversationMemory.created_at.asc())
        .all()
    )

    return {
        "exported_at": datetime.now(timezone.utc).isoformat(),
        "user": {
            "id": current_user.id,
            "full_name": current_user.full_name,
            "email": current_user.email,
            "created_at": current_user.created_at.isoformat(),
        },
        "preferences": {
            "preferred_language": prefs.preferred_language,
            "theme_tone": prefs.theme_tone,
            "check_in_frequency": prefs.check_in_frequency,
            "show_rag_sources": prefs.show_rag_sources,
        },
        "consent": {
            "privacy_consent": consent.privacy_consent,
            "memory_enabled": consent.memory_enabled,
            "allow_mood_context": consent.allow_mood_context,
            "allow_assessment_context": consent.allow_assessment_context,
        },
        "mood_entries": [
            {
                "id": m.id,
                "mood_label": m.mood_label,
                "mood_score": m.mood_score,
                "energy_level": m.energy_level,
                "journal_text": m.journal_text,
                "triggers": m.triggers,
                "recorded_at": m.recorded_at.isoformat(),
            }
            for m in moods
        ],
        "assessments": [
            {
                "id": a.id,
                "assessment_type": a.assessment_type,
                "status": a.status,
                "total_score": a.total_score,
                "severity_level": a.severity_level,
                "item9_flagged": a.item9_flagged,
                "started_at": a.started_at.isoformat(),
                "completed_at": a.completed_at.isoformat() if a.completed_at else None,
                "responses": [
                    {
                        "question_index": r.question_index,
                        "question_text": r.question_text,
                        "response_value": r.response_value,
                        "response_label": r.response_label,
                    }
                    for r in a.responses
                ],
            }
            for a in assessments
        ],
        "exercise_sessions": [
            {
                "id": ex.id,
                "title": ex.title,
                "category": ex.category,
                "status": ex.status,
                "duration_seconds": ex.duration_seconds,
                "session_data": ex.session_data,
                "started_at": ex.started_at.isoformat(),
                "completed_at": ex.completed_at.isoformat() if ex.completed_at else None,
            }
            for ex in exercises
        ],
        "activity_plans": [
            {
                "id": p.id,
                "activity_name": p.activity_name,
                "goal_description": p.goal_description,
                "planned_date": p.planned_date.isoformat() if p.planned_date else None,
                "status": p.status,
            }
            for p in plans
        ],
        "memories": [
            {
                "id": mem.id,
                "summary": mem.summary,
                "key_concerns": mem.key_concerns,
                "created_at": mem.created_at.isoformat(),
            }
            for mem in memories
        ],
        "emergency_contacts": [
            {
                "id": ec.id,
                "full_name": ec.full_name,
                "relationship": ec.contact_relationship,
                "country_code": ec.country_code,
                "mobile_number": ec.mobile_number,
                "alt_country_code": ec.alt_country_code,
                "alt_mobile_number": ec.alt_mobile_number,
                "is_primary": ec.is_primary,
                "authorization_confirmed": ec.authorization_confirmed,
                "created_at": ec.created_at.isoformat(),
            }
            for ec in db.query(EmergencyContact).filter(EmergencyContact.user_id == current_user.id).order_by(EmergencyContact.created_at.asc()).all()
        ],
        "conversations": [
            {
                "id": c.id,
                "title": c.title,
                "created_at": c.created_at.isoformat(),
                "messages": [
                    {
                        "id": msg.id,
                        "role": msg.role,
                        "content": msg.content,
                        "is_safety_triggered": msg.is_safety_triggered,
                        "created_at": msg.created_at.isoformat(),
                    }
                    for msg in c.messages
                ],
            }
            for c in conversations
        ],
    }


@router.delete("/account")
def delete_account(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Permanently delete the authenticated user and all associated records."""
    db.query(TherapistConnection).filter(
        (TherapistConnection.patient_id == current_user.id)
        | (TherapistConnection.therapist_id == current_user.id)
    ).delete(synchronize_session=False)
    db.delete(current_user)
    db.commit()
    return {"message": "Your account and all associated data have been permanently deleted."}
