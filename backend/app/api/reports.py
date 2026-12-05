from datetime import datetime, timezone
from pathlib import Path
from typing import List

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.core.security import get_current_user
from app.database.database import get_db
from app.database.models import (
    ReportShare,
    TherapistConnection,
    TherapyReport,
    User,
)
from app.schemas.reports import (
    ReportGenerateRequest,
    ReportPreviewRequest,
    ReportShareRequest,
    ReportShareResponse,
    TherapyReportSummaryResponse,
)
from app.services.report_service import (
    build_report_preview_data,
    generate_therapy_report_pdf,
)

router = APIRouter(prefix="/reports", tags=["Personalized Therapy Reports"])


def _serialize_report(report: TherapyReport, db: Session) -> TherapyReportSummaryResponse:
    shares_out: List[ReportShareResponse] = []
    for sh in report.shares:
        therapist = db.query(User).filter(User.id == sh.therapist_id).first()
        shares_out.append(
            ReportShareResponse(
                id=sh.id,
                report_id=sh.report_id,
                therapist_id=sh.therapist_id,
                therapist_name=therapist.full_name if therapist else "Therapist",
                consent_confirmed=sh.consent_confirmed,
                consent_confirmed_at=sh.consent_confirmed_at,
                shared_at=sh.shared_at,
                revoked_at=sh.revoked_at,
                patient_note=sh.patient_note,
            )
        )
    return TherapyReportSummaryResponse(
        id=report.id,
        title=report.title,
        date_from=report.date_from,
        date_to=report.date_to,
        included_sections=report.included_sections or [],
        created_at=report.created_at,
        shares=shares_out,
        report_payload=report.report_payload,
    )


@router.post("/preview")
def preview_therapy_report(
    payload: ReportPreviewRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Build live preview data from the user's real DB records for review/editing before PDF generation."""
    return build_report_preview_data(db, current_user, payload.date_from, payload.date_to)


@router.post("/generate", response_model=TherapyReportSummaryResponse, status_code=status.HTTP_201_CREATED)
def generate_therapy_report(
    payload: ReportGenerateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Generate and persist a personalized PDF therapy report based on user-selected/edited records."""
    preview = build_report_preview_data(db, current_user, payload.date_from, payload.date_to)

    moods = preview["mood_records"]
    if payload.selected_mood_ids is not None:
        allowed_m = set(payload.selected_mood_ids)
        moods = [m for m in moods if m["id"] in allowed_m]

    scores = [m["mood_score"] for m in moods]
    mood_summary = {
        "count": len(moods),
        "average_score": round(sum(scores) / len(scores), 2) if scores else None,
        "min_score": min(scores) if scores else None,
        "max_score": max(scores) if scores else None,
    }

    screenings = preview["screening_records"]
    if payload.selected_assessment_ids is not None:
        allowed_a = set(payload.selected_assessment_ids)
        screenings = [s for s in screenings if s["id"] in allowed_a]

    activities = preview["activity_records"]
    if payload.selected_exercise_ids is not None:
        allowed_e = set(payload.selected_exercise_ids)
        activities = [a for a in activities if a["id"] in allowed_e]

    journals = preview["journal_entries"]
    if payload.selected_journal_keys is not None:
        allowed_j = set(payload.selected_journal_keys)
        journals = [j for j in journals if j["key"] in allowed_j]

    report_payload = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "included_sections": payload.included_sections,
        "user_info": preview["user_info"],
        "main_concerns": [c.strip() for c in payload.main_concerns if c and c.strip()],
        "user_reported_triggers": [t.strip() for t in payload.user_reported_triggers if t and t.strip()],
        "user_statements": (payload.user_statements or "").strip(),
        "mood_summary": mood_summary,
        "mood_records": moods,
        "screening_records": screenings,
        "activity_records": activities,
        "journal_entries": journals,
        "discussion_topics": [t.strip() for t in payload.discussion_topics if t and t.strip()],
        "approved_ai_observations": [o.strip() for o in payload.approved_ai_observations if o and o.strip()],
    }

    pdf_path = generate_therapy_report_pdf(current_user.id, payload.title.strip(), report_payload)

    report = TherapyReport(
        user_id=current_user.id,
        title=payload.title.strip(),
        date_from=payload.date_from,
        date_to=payload.date_to,
        report_payload=report_payload,
        file_path=str(pdf_path),
        included_sections=payload.included_sections,
    )
    db.add(report)
    db.commit()
    db.refresh(report)
    return _serialize_report(report, db)


@router.get("", response_model=List[TherapyReportSummaryResponse])
def list_my_reports(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    reports = (
        db.query(TherapyReport)
        .filter(TherapyReport.user_id == current_user.id)
        .order_by(TherapyReport.created_at.desc())
        .all()
    )
    return [_serialize_report(r, db) for r in reports]


@router.get("/{report_id}/download")
def download_therapy_report(
    report_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Authenticated PDF download.
    Allowed ONLY for the owning user OR a connected therapist with an active, consented ReportShare.
    """
    report = db.query(TherapyReport).filter(TherapyReport.id == report_id).first()
    if report is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report not found.")

    authorized = False
    if report.user_id == current_user.id:
        authorized = True
    elif current_user.role == "therapist":
        active_share = (
            db.query(ReportShare)
            .filter(
                ReportShare.report_id == report.id,
                ReportShare.therapist_id == current_user.id,
                ReportShare.consent_confirmed.is_(True),
                ReportShare.revoked_at.is_(None),
            )
            .first()
        )
        if active_share is not None:
            authorized = True

    if not authorized:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not authorized to access this report.",
        )

    pdf_file = Path(report.file_path)
    if not pdf_file.exists():
        # Regenerate cleanly from persisted report_payload if file missing on disk
        pdf_file = generate_therapy_report_pdf(report.user_id, report.title, report.report_payload)
        report.file_path = str(pdf_file)
        db.commit()

    safe_filename = f"MindCare_Therapy_Report_{report.id}.pdf"
    return FileResponse(
        path=str(pdf_file),
        media_type="application/pdf",
        filename=safe_filename,
    )


@router.post("/{report_id}/share", response_model=ReportShareResponse, status_code=status.HTTP_201_CREATED)
def share_report_with_therapist(
    report_id: int,
    payload: ReportShareRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Explicitly share a generated report with an accepted connected therapist after consent confirmation."""
    report = (
        db.query(TherapyReport)
        .filter(TherapyReport.id == report_id, TherapyReport.user_id == current_user.id)
        .first()
    )
    if report is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report not found.")

    connection = (
        db.query(TherapistConnection)
        .filter(
            TherapistConnection.patient_id == current_user.id,
            TherapistConnection.therapist_id == payload.therapist_id,
            TherapistConnection.status == "accepted",
        )
        .first()
    )
    if connection is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You can only share reports with therapists who have an accepted connection with you.",
        )

    existing_active = (
        db.query(ReportShare)
        .filter(
            ReportShare.report_id == report.id,
            ReportShare.therapist_id == payload.therapist_id,
            ReportShare.revoked_at.is_(None),
        )
        .first()
    )
    if existing_active:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This report is already actively shared with this therapist.",
        )

    now = datetime.now(timezone.utc)
    share = ReportShare(
        report_id=report.id,
        patient_id=current_user.id,
        therapist_id=payload.therapist_id,
        consent_confirmed=True,
        consent_confirmed_at=now,
        shared_at=now,
        patient_note=payload.patient_note.strip() if payload.patient_note else None,
    )
    db.add(share)
    db.commit()
    db.refresh(share)

    therapist = db.query(User).filter(User.id == payload.therapist_id).first()
    return ReportShareResponse(
        id=share.id,
        report_id=share.report_id,
        therapist_id=share.therapist_id,
        therapist_name=therapist.full_name if therapist else "Therapist",
        consent_confirmed=share.consent_confirmed,
        consent_confirmed_at=share.consent_confirmed_at,
        shared_at=share.shared_at,
        revoked_at=share.revoked_at,
        patient_note=share.patient_note,
    )


@router.post("/{report_id}/shares/{share_id}/revoke", response_model=ReportShareResponse)
def revoke_report_share(
    report_id: int,
    share_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    share = (
        db.query(ReportShare)
        .filter(
            ReportShare.id == share_id,
            ReportShare.report_id == report_id,
            ReportShare.patient_id == current_user.id,
        )
        .first()
    )
    if share is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Share record not found.")

    if share.revoked_at is None:
        share.revoked_at = datetime.now(timezone.utc)
        db.commit()
        db.refresh(share)

    therapist = db.query(User).filter(User.id == share.therapist_id).first()
    return ReportShareResponse(
        id=share.id,
        report_id=share.report_id,
        therapist_id=share.therapist_id,
        therapist_name=therapist.full_name if therapist else "Therapist",
        consent_confirmed=share.consent_confirmed,
        consent_confirmed_at=share.consent_confirmed_at,
        shared_at=share.shared_at,
        revoked_at=share.revoked_at,
        patient_note=share.patient_note,
    )


@router.delete("/{report_id}")
def delete_report(
    report_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    report = (
        db.query(TherapyReport)
        .filter(TherapyReport.id == report_id, TherapyReport.user_id == current_user.id)
        .first()
    )
    if report is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report not found.")

    pdf_file = Path(report.file_path)
    db.delete(report)
    db.commit()
    if pdf_file.exists():
        try:
            pdf_file.unlink()
        except OSError:
            pass
    return {"message": "Report deleted.", "report_id": report_id}
