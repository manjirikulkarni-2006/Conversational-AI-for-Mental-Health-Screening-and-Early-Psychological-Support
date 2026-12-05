from datetime import date, datetime, timezone
from typing import List

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.security import get_current_user
from app.database.database import get_db
from app.database.models import (
    ActivityPlan,
    CBTExerciseSession,
    ExerciseFeedback,
    User,
)
from app.schemas.wellness import (
    ActivityPlanResponse,
    ActivityPlanUpdateRequest,
    ExerciseCatalogItem,
    ExerciseSessionCreateRequest,
    ExerciseSessionResponse,
    ExerciseSessionUpdateRequest,
)
from app.services.exercise_catalog import get_exercise_by_id, list_exercises

router = APIRouter(prefix="/exercises", tags=["CBT & Self-Help Exercises"])


@router.get("", response_model=List[ExerciseCatalogItem])
def get_exercises():
    return [ExerciseCatalogItem(**item) for item in list_exercises()]


@router.post("/sessions", response_model=ExerciseSessionResponse, status_code=status.HTTP_201_CREATED)
def create_exercise_session(
    payload: ExerciseSessionCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    catalog_item = get_exercise_by_id(payload.exercise_id)
    if catalog_item is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Exercise not found.")

    completed_at = datetime.now(timezone.utc) if payload.status == "completed" else None
    session_obj = CBTExerciseSession(
        user_id=current_user.id,
        exercise_id=catalog_item["id"],
        category=catalog_item["category"],
        title=catalog_item["title"],
        status=payload.status,
        duration_seconds=payload.duration_seconds,
        session_data=payload.session_data,
        completed_at=completed_at,
    )
    db.add(session_obj)
    db.flush()

    # If behavioral activation, create corresponding ActivityPlan entry
    if catalog_item["category"] == "behavioral_activation":
        activity_name = (payload.session_data.get("activity_name") or "").strip()
        if activity_name:
            planned_dt = payload.planned_date
            raw_date = payload.session_data.get("planned_date")
            if planned_dt is None and isinstance(raw_date, str) and raw_date:
                try:
                    planned_dt = date.fromisoformat(raw_date)
                except ValueError:
                    planned_dt = None
            plan_status = payload.session_data.get("completion_status") or "planned"
            if plan_status not in {"planned", "completed", "skipped"}:
                plan_status = "planned"

            db.add(
                ActivityPlan(
                    user_id=current_user.id,
                    exercise_session_id=session_obj.id,
                    activity_name=activity_name,
                    goal_description=payload.session_data.get("realistic_goal"),
                    planned_date=planned_dt,
                    status=plan_status,
                )
            )

    db.commit()
    db.refresh(session_obj)
    return ExerciseSessionResponse.model_validate(session_obj)


@router.put("/sessions/{session_id}", response_model=ExerciseSessionResponse)
def update_exercise_session(
    session_id: int,
    payload: ExerciseSessionUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    session_obj = (
        db.query(CBTExerciseSession)
        .filter(
            CBTExerciseSession.id == session_id,
            CBTExerciseSession.user_id == current_user.id,
        )
        .first()
    )
    if session_obj is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Exercise session not found."
        )

    if payload.session_data is not None:
        merged = dict(session_obj.session_data or {})
        merged.update(payload.session_data)
        session_obj.session_data = merged

    if payload.duration_seconds is not None:
        session_obj.duration_seconds = payload.duration_seconds

    if payload.status is not None:
        session_obj.status = payload.status
        if payload.status == "completed" and session_obj.completed_at is None:
            session_obj.completed_at = datetime.now(timezone.utc)

    if payload.helpfulness_rating is not None:
        db.add(
            ExerciseFeedback(
                user_id=current_user.id,
                exercise_session_id=session_obj.id,
                helpfulness_rating=payload.helpfulness_rating,
                mood_before=payload.mood_before,
                mood_after=payload.mood_after,
                feedback_notes=payload.feedback_notes,
            )
        )

    # Sync linked activity plan status if behavioral activation
    if session_obj.category == "behavioral_activation":
        plan = (
            db.query(ActivityPlan)
            .filter(
                ActivityPlan.exercise_session_id == session_obj.id,
                ActivityPlan.user_id == current_user.id,
            )
            .first()
        )
        if plan:
            comp = (session_obj.session_data or {}).get("completion_status")
            if comp in {"planned", "completed", "skipped"}:
                plan.status = comp
            elif payload.status == "completed":
                plan.status = "completed"

    db.commit()
    db.refresh(session_obj)
    return ExerciseSessionResponse.model_validate(session_obj)


@router.get("/history", response_model=List[ExerciseSessionResponse])
def get_exercise_history(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    sessions = (
        db.query(CBTExerciseSession)
        .filter(CBTExerciseSession.user_id == current_user.id)
        .order_by(CBTExerciseSession.started_at.desc())
        .all()
    )
    return [ExerciseSessionResponse.model_validate(s) for s in sessions]


@router.get("/plans", response_model=List[ActivityPlanResponse])
def get_activity_plans(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    plans = (
        db.query(ActivityPlan)
        .filter(ActivityPlan.user_id == current_user.id)
        .order_by(ActivityPlan.created_at.desc())
        .all()
    )
    return [ActivityPlanResponse.model_validate(p) for p in plans]


@router.put("/plans/{plan_id}", response_model=ActivityPlanResponse)
def update_activity_plan(
    plan_id: int,
    payload: ActivityPlanUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    plan = (
        db.query(ActivityPlan)
        .filter(ActivityPlan.id == plan_id, ActivityPlan.user_id == current_user.id)
        .first()
    )
    if plan is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Activity plan not found.")
    plan.status = payload.status
    db.commit()
    db.refresh(plan)
    return ActivityPlanResponse.model_validate(plan)
