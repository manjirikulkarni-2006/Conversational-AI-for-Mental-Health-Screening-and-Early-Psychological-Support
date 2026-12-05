from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List

from sqlalchemy.orm import Session

from app.database.models import (
    ActivityPlan,
    Assessment,
    CBTExerciseSession,
    Conversation,
    MoodEntry,
)


def get_progress_overview(db: Session, user_id: int, days: int = 30) -> Dict[str, Any]:
    """
    Compute overview metrics strictly from actual database records.
    Never fabricates trends or clinical improvement claims on insufficient data.
    """
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)

    mood_entries = (
        db.query(MoodEntry)
        .filter(MoodEntry.user_id == user_id, MoodEntry.recorded_at >= cutoff)
        .order_by(MoodEntry.recorded_at.asc())
        .all()
    )

    assessments = (
        db.query(Assessment)
        .filter(Assessment.user_id == user_id, Assessment.status == "completed")
        .order_by(Assessment.completed_at.asc())
        .all()
    )

    exercises = (
        db.query(CBTExerciseSession)
        .filter(CBTExerciseSession.user_id == user_id)
        .order_by(CBTExerciseSession.started_at.desc())
        .all()
    )

    activity_plans = (
        db.query(ActivityPlan)
        .filter(ActivityPlan.user_id == user_id)
        .order_by(ActivityPlan.created_at.desc())
        .all()
    )

    mood_trend = [
        {
            "id": m.id,
            "date": m.recorded_at.strftime("%Y-%m-%d"),
            "timestamp": m.recorded_at.isoformat(),
            "mood_score": m.mood_score,
            "energy_level": m.energy_level,
            "mood_label": m.mood_label,
        }
        for m in mood_entries
    ]

    avg_mood = (
        round(sum(m.mood_score for m in mood_entries) / len(mood_entries), 2)
        if mood_entries
        else None
    )

    screening_history = [
        {
            "id": a.id,
            "assessment_type": a.assessment_type,
            "total_score": a.total_score,
            "severity_level": a.severity_level,
            "item9_flagged": a.item9_flagged,
            "completed_at": a.completed_at.isoformat() if a.completed_at else None,
            "date": a.completed_at.strftime("%Y-%m-%d") if a.completed_at else None,
        }
        for a in assessments
    ]

    completed_exercises = [e for e in exercises if e.status == "completed"]
    in_progress_exercises = [e for e in exercises if e.status != "completed"]

    category_counts: Dict[str, int] = {}
    for ex in completed_exercises:
        category_counts[ex.category] = category_counts.get(ex.category, 0) + 1

    observations: List[str] = []
    if len(mood_entries) == 0:
        observations.append("No mood check-ins recorded in this date range yet. Logging moods regularly helps reveal real patterns.")
    elif len(mood_entries) < 3:
        observations.append(
            f"You have {len(mood_entries)} mood check-in(s) in the last {days} days. At least 3 entries are needed before observing patterns."
        )
    else:
        observations.append(
            f"Across {len(mood_entries)} mood check-in(s) in the last {days} days, your average mood rating is {avg_mood}/10."
        )

    if completed_exercises:
        observations.append(
            f"You have completed {len(completed_exercises)} CBT/self-help exercise session(s)."
        )

    if assessments:
        latest = assessments[-1]
        observations.append(
            f"Most recent completed screening: {latest.assessment_type} with score {latest.total_score} ({latest.severity_level})."
        )

    return {
        "days": days,
        "mood_count": len(mood_entries),
        "average_mood_score": avg_mood,
        "mood_trend": mood_trend,
        "screening_history": screening_history,
        "exercise_summary": {
            "total": len(exercises),
            "completed": len(completed_exercises),
            "in_progress": len(in_progress_exercises),
            "by_category": category_counts,
        },
        "recent_exercises": [
            {
                "id": e.id,
                "title": e.title,
                "category": e.category,
                "status": e.status,
                "started_at": e.started_at.isoformat(),
                "completed_at": e.completed_at.isoformat() if e.completed_at else None,
            }
            for e in exercises[:10]
        ],
        "activity_plans": [
            {
                "id": p.id,
                "activity_name": p.activity_name,
                "goal_description": p.goal_description,
                "planned_date": p.planned_date.isoformat() if p.planned_date else None,
                "status": p.status,
            }
            for p in activity_plans
        ],
        "observations": observations,
    }


def get_weekly_summary(db: Session, user_id: int) -> Dict[str, Any]:
    """Summarize actual recorded activity over the past 7 days."""
    now = datetime.now(timezone.utc)
    week_start = now - timedelta(days=7)

    moods = (
        db.query(MoodEntry)
        .filter(MoodEntry.user_id == user_id, MoodEntry.recorded_at >= week_start)
        .order_by(MoodEntry.recorded_at.asc())
        .all()
    )
    exercises_completed = (
        db.query(CBTExerciseSession)
        .filter(
            CBTExerciseSession.user_id == user_id,
            CBTExerciseSession.status == "completed",
            CBTExerciseSession.completed_at >= week_start,
        )
        .count()
    )
    assessments_completed = (
        db.query(Assessment)
        .filter(
            Assessment.user_id == user_id,
            Assessment.status == "completed",
            Assessment.completed_at >= week_start,
        )
        .count()
    )
    conversations_active = (
        db.query(Conversation)
        .filter(Conversation.user_id == user_id, Conversation.updated_at >= week_start)
        .count()
    )

    trigger_counts: Dict[str, int] = {}
    for m in moods:
        for trig in m.triggers or []:
            t = str(trig).strip()
            if t:
                trigger_counts[t] = trigger_counts.get(t, 0) + 1

    top_triggers = sorted(
        [{"trigger": k, "count": v} for k, v in trigger_counts.items()],
        key=lambda x: x["count"],
        reverse=True,
    )[:5]

    avg_mood = round(sum(m.mood_score for m in moods) / len(moods), 2) if moods else None
    min_mood = min((m.mood_score for m in moods), default=None)
    max_mood = max((m.mood_score for m in moods), default=None)

    return {
        "period_start": week_start.date().isoformat(),
        "period_end": now.date().isoformat(),
        "mood_entries_count": len(moods),
        "average_mood_score": avg_mood,
        "lowest_mood_score": min_mood,
        "highest_mood_score": max_mood,
        "exercises_completed_count": exercises_completed,
        "assessments_completed_count": assessments_completed,
        "conversations_count": conversations_active,
        "top_triggers": top_triggers,
    }
