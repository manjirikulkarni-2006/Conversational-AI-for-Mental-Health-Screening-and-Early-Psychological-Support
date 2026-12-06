from typing import Any, Dict, List

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.security import get_current_user
from app.database.database import get_db
from app.database.models import (
    ActivityPlan,
    Assessment,
    CBTExerciseSession,
    Conversation,
    MoodEntry,
    TherapistConnection,
    TherapistMessage,
    User,
)

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])


def _build_therapist_overview(db: Session, user_id: int) -> Dict[str, Any]:
    conns = (
        db.query(TherapistConnection)
        .filter(TherapistConnection.patient_id == user_id)
        .order_by(TherapistConnection.updated_at.desc())
        .all()
    )
    accepted = [c for c in conns if c.status == "accepted"]
    pending = [c for c in conns if c.status == "pending"]
    unread_count = (
        db.query(TherapistMessage)
        .filter(
            TherapistMessage.recipient_id == user_id,
            TherapistMessage.is_read.is_(False),
        )
        .count()
    )
    primary_therapist = None
    if accepted:
        t_user = db.query(User).filter(User.id == accepted[0].therapist_id).first()
        if t_user:
            primary_therapist = {
                "connection_id": accepted[0].id,
                "therapist_id": t_user.id,
                "full_name": t_user.full_name,
            }
    return {
        "connected_count": len(accepted),
        "pending_count": len(pending),
        "unread_messages_count": unread_count,
        "primary_therapist": primary_therapist,
    }


@router.get("")
def get_dashboard(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """
    Return real, user-scoped dashboard overview data from database records.
    Returns explicit empty/null fields when no data exists—never fabricated stats.
    """
    moods = (
        db.query(MoodEntry)
        .filter(MoodEntry.user_id == current_user.id)
        .order_by(MoodEntry.recorded_at.desc())
        .limit(14)
        .all()
    )

    latest_mood = (
        {
            "id": moods[0].id,
            "mood_label": moods[0].mood_label,
            "mood_score": moods[0].mood_score,
            "energy_level": moods[0].energy_level,
            "recorded_at": moods[0].recorded_at.isoformat(),
        }
        if moods
        else None
    )

    mood_chart = [
        {
            "date": m.recorded_at.strftime("%b %d"),
            "full_date": m.recorded_at.isoformat(),
            "mood_score": m.mood_score,
            "mood_label": m.mood_label,
        }
        for m in reversed(moods)
    ]

    latest_phq9 = (
        db.query(Assessment)
        .filter(
            Assessment.user_id == current_user.id,
            Assessment.assessment_type == "PHQ-9",
            Assessment.status == "completed",
        )
        .order_by(Assessment.completed_at.desc())
        .first()
    )
    latest_gad7 = (
        db.query(Assessment)
        .filter(
            Assessment.user_id == current_user.id,
            Assessment.assessment_type == "GAD-7",
            Assessment.status == "completed",
        )
        .order_by(Assessment.completed_at.desc())
        .first()
    )
    total_assessments_completed = (
        db.query(Assessment)
        .filter(Assessment.user_id == current_user.id, Assessment.status == "completed")
        .count()
    )

    exercises = (
        db.query(CBTExerciseSession)
        .filter(CBTExerciseSession.user_id == current_user.id)
        .order_by(CBTExerciseSession.updated_at.desc())
        .limit(10)
        .all()
    )
    completed_exercises_count = (
        db.query(CBTExerciseSession)
        .filter(
            CBTExerciseSession.user_id == current_user.id,
            CBTExerciseSession.status == "completed",
        )
        .count()
    )
    pending_plans = (
        db.query(ActivityPlan)
        .filter(
            ActivityPlan.user_id == current_user.id,
            ActivityPlan.status == "planned",
        )
        .order_by(ActivityPlan.planned_date.asc())
        .limit(5)
        .all()
    )

    conversations = (
        db.query(Conversation)
        .filter(Conversation.user_id == current_user.id)
        .order_by(Conversation.updated_at.desc())
        .limit(5)
        .all()
    )

    # Build unified recent activity feed sorted by timestamp
    activities: List[Dict[str, Any]] = []
    for m in moods[:5]:
        activities.append(
            {
                "type": "mood",
                "id": m.id,
                "title": f"Mood logged: {m.mood_label} ({m.mood_score}/10)",
                "timestamp": m.recorded_at.isoformat(),
                "route": "/progress",
            }
        )
    for a in [latest_phq9, latest_gad7]:
        if a and a.completed_at:
            activities.append(
                {
                    "type": "assessment",
                    "id": a.id,
                    "title": f"{a.assessment_type} completed: {a.total_score} ({a.severity_level})",
                    "timestamp": a.completed_at.isoformat(),
                    "route": "/assessments",
                }
            )
    for ex in exercises[:5]:
        activities.append(
            {
                "type": "exercise",
                "id": ex.id,
                "title": f"{ex.title} ({ex.status.replace('_', ' ')})",
                "timestamp": ex.updated_at.isoformat(),
                "route": "/exercises",
            }
        )
    for c in conversations[:5]:
        activities.append(
            {
                "type": "conversation",
                "id": c.id,
                "title": f"Support chat: {c.title}",
                "timestamp": c.updated_at.isoformat(),
                "route": f"/chat?conversation={c.id}",
            }
        )

    activities.sort(key=lambda item: item["timestamp"], reverse=True)

    return {
        "user": {
            "id": current_user.id,
            "full_name": current_user.full_name,
            "email": current_user.email,
        },
        "mood_overview": {
            "latest_mood": latest_mood,
            "total_entries": db.query(MoodEntry).filter(MoodEntry.user_id == current_user.id).count(),
            "average_recent": (
                round(sum(m.mood_score for m in moods) / len(moods), 1)
                if len(moods) >= 2
                else None
            ),
            "chart_data": mood_chart,
        },
        "assessment_overview": {
            "total_completed": total_assessments_completed,
            "latest_phq9": (
                {
                    "id": latest_phq9.id,
                    "total_score": latest_phq9.total_score,
                    "severity_level": latest_phq9.severity_level,
                    "completed_at": latest_phq9.completed_at.isoformat() if latest_phq9.completed_at else None,
                    "item9_flagged": latest_phq9.item9_flagged,
                }
                if latest_phq9
                else None
            ),
            "latest_gad7": (
                {
                    "id": latest_gad7.id,
                    "total_score": latest_gad7.total_score,
                    "severity_level": latest_gad7.severity_level,
                    "completed_at": latest_gad7.completed_at.isoformat() if latest_gad7.completed_at else None,
                }
                if latest_gad7
                else None
            ),
        },
        "exercise_overview": {
            "completed_count": completed_exercises_count,
            "pending_activities_count": len(pending_plans),
            "pending_activities": [
                {
                    "id": p.id,
                    "activity_name": p.activity_name,
                    "planned_date": p.planned_date.isoformat() if p.planned_date else None,
                    "status": p.status,
                }
                for p in pending_plans
            ],
            "recent_exercises": [
                {
                    "id": ex.id,
                    "exercise_id": ex.exercise_id,
                    "title": ex.title,
                    "category": ex.category,
                    "status": ex.status,
                    "updated_at": ex.updated_at.isoformat(),
                }
                for ex in exercises[:4]
            ],
        },
        "recent_activity": activities[:10],
        "therapist_overview": _build_therapist_overview(db, current_user.id),
    }
