from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.security import get_current_user
from app.database.database import get_db
from app.database.models import User
from app.services.progress_service import get_progress_overview, get_weekly_summary

router = APIRouter(prefix="/progress", tags=["Progress & Insights"])


@router.get("/overview")
def progress_overview(
    days: int = Query(30, ge=7, le=365),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return get_progress_overview(db=db, user_id=current_user.id, days=days)


@router.get("/weekly")
def progress_weekly(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return get_weekly_summary(db=db, user_id=current_user.id)
