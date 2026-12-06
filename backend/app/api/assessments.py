from datetime import datetime, timezone
from typing import Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.security import get_current_user
from app.database.database import get_db
from app.database.models import Assessment, AssessmentResponse, User
from app.schemas.assessments import (
    AssessmentAnswerRequest,
    AssessmentDetailResponse,
    AssessmentQuestionItem,
    AssessmentResponseItem,
    AssessmentStartRequest,
    AssessmentSummaryResponse,
)
from app.services import report_service
from app.services.safety_service import safety_service
from app.services.screening_service import (
    SCREENING_DISCLAIMER,
    SCREENING_TIMEFRAME,
    STANDARD_OPTIONS,
    get_option_label,
    get_questions_for_type,
    score_assessment,
)

router = APIRouter(prefix="/assessments", tags=["Mental Health Screening"])


def _build_detail_response(assessment: Assessment, db: Session) -> AssessmentDetailResponse:
    questions = get_questions_for_type(assessment.assessment_type)
    question_items = [
        AssessmentQuestionItem(index=idx, text=q_text, options=STANDARD_OPTIONS)
        for idx, q_text in enumerate(questions)
    ]
    responses = (
        db.query(AssessmentResponse)
        .filter(AssessmentResponse.assessment_id == assessment.id)
        .order_by(AssessmentResponse.question_index.asc())
        .all()
    )
    safety_alert: Optional[Dict] = None
    if assessment.item9_flagged:
        safety_alert = safety_service.evaluate_phq9_item9(1).to_dict()
        safety_alert["message"] = safety_service.evaluate_phq9_item9(1).response_text

    return AssessmentDetailResponse(
        id=assessment.id,
        assessment_type=assessment.assessment_type,
        status=assessment.status,
        total_score=assessment.total_score,
        severity_level=assessment.severity_level,
        interpretation=assessment.interpretation,
        item9_flagged=assessment.item9_flagged,
        started_at=assessment.started_at,
        completed_at=assessment.completed_at,
        timeframe_prompt=SCREENING_TIMEFRAME,
        disclaimer=SCREENING_DISCLAIMER,
        questions=question_items,
        responses=[AssessmentResponseItem.model_validate(r) for r in responses],
        safety_alert=safety_alert,
    )


@router.post("/start", response_model=AssessmentDetailResponse, status_code=status.HTTP_201_CREATED)
def start_assessment(
    payload: AssessmentStartRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    assessment = Assessment(
        user_id=current_user.id,
        assessment_type=payload.assessment_type,
        status="in_progress",
    )
    db.add(assessment)
    db.commit()
    db.refresh(assessment)
    return _build_detail_response(assessment, db)


@router.post("/{assessment_id}/answer", response_model=AssessmentDetailResponse)
def answer_question(
    assessment_id: int,
    payload: AssessmentAnswerRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    assessment = (
        db.query(Assessment)
        .filter(Assessment.id == assessment_id, Assessment.user_id == current_user.id)
        .first()
    )
    if assessment is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Assessment not found.")
    if assessment.status == "completed":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Completed assessments cannot be modified.",
        )

    questions = get_questions_for_type(assessment.assessment_type)
    if payload.question_index < 0 or payload.question_index >= len(questions):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Question index must be between 0 and {len(questions) - 1} for {assessment.assessment_type}.",
        )

    q_text = questions[payload.question_index]
    label = get_option_label(payload.response_value)

    existing = (
        db.query(AssessmentResponse)
        .filter(
            AssessmentResponse.assessment_id == assessment.id,
            AssessmentResponse.question_index == payload.question_index,
        )
        .first()
    )
    if existing:
        existing.response_value = payload.response_value
        existing.response_label = label
    else:
        db.add(
            AssessmentResponse(
                assessment_id=assessment.id,
                user_id=current_user.id,
                question_index=payload.question_index,
                question_text=q_text,
                response_value=payload.response_value,
                response_label=label,
            )
        )

    # Independent PHQ-9 Item 9 safety signal check immediately upon answer
    if assessment.assessment_type == "PHQ-9" and payload.question_index == 8:
        assessment.item9_flagged = payload.response_value >= 1

    db.commit()
    db.refresh(assessment)
    return _build_detail_response(assessment, db)


@router.post("/{assessment_id}/complete", response_model=AssessmentDetailResponse)
def complete_assessment(
    assessment_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    assessment = (
        db.query(Assessment)
        .filter(Assessment.id == assessment_id, Assessment.user_id == current_user.id)
        .first()
    )
    if assessment is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Assessment not found.")

    if assessment.status == "completed":
        return _build_detail_response(assessment, db)

    responses = (
        db.query(AssessmentResponse)
        .filter(AssessmentResponse.assessment_id == assessment.id)
        .all()
    )
    response_map = {r.question_index: r.response_value for r in responses}
    expected_count = len(get_questions_for_type(assessment.assessment_type))

    if len(response_map) != expected_count:
        missing = [i + 1 for i in range(expected_count) if i not in response_map]
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Please answer all questions before completing. Missing question(s): {missing}",
        )

    total_score, severity_level, interpretation, item9_flagged = score_assessment(
        assessment.assessment_type, response_map
    )

    assessment.total_score = total_score
    assessment.severity_level = severity_level
    assessment.interpretation = interpretation
    assessment.item9_flagged = item9_flagged
    assessment.status = "completed"
    assessment.completed_at = datetime.now(timezone.utc)

    db.commit()
    db.refresh(assessment)
    report_service.get_or_generate_latest_report(
        db,
        current_user.id,
        trigger_source="assessment_completed",
    )
    return _build_detail_response(assessment, db)


@router.get("/history", response_model=List[AssessmentSummaryResponse])
def get_assessment_history(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    assessments = (
        db.query(Assessment)
        .filter(Assessment.user_id == current_user.id)
        .order_by(Assessment.started_at.desc())
        .all()
    )
    return [AssessmentSummaryResponse.model_validate(a) for a in assessments]


@router.get("/{assessment_id}", response_model=AssessmentDetailResponse)
def get_assessment_detail(
    assessment_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    assessment = (
        db.query(Assessment)
        .filter(Assessment.id == assessment_id, Assessment.user_id == current_user.id)
        .first()
    )
    if assessment is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Assessment not found.")
    return _build_detail_response(assessment, db)
