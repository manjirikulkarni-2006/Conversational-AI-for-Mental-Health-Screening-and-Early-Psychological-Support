import hashlib
import json
import secrets
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.database.models import (
    Assessment,
    Conversation,
    ConversationMemory,
    Message,
    MoodEntry,
    PatientMentalHealthReport,
    ReportAccessLog,
    TherapistConnection,
    User,
    UserConsentSetting,
)
from app.schemas.reports import (
    PatientMentalHealthReportResponse,
    ReportAccessLogItem,
    ReportVersionItem,
    TherapistPatientReportEnvelope,
    TherapistPatientReportSummary,
)
from app.services.audit_service import record_audit_log
from app.services.pdf_generator import generate_mental_health_report_pdf
from app.services.progress_service import get_progress_overview, get_weekly_summary

NON_DIAGNOSTIC_DISCLAIMER = (
    "IMPORTANT NON-DIAGNOSTIC NOTICE: This MindCare AI Mental Health Screening Report summarizes "
    "self-reported preliminary screening scores (PHQ-9 and GAD-7), mood check-ins, CBT exercise "
    "progress, and consent-approved chatbot summaries stored in the system. It does NOT constitute "
    "a medical or psychiatric diagnosis and must be reviewed alongside a qualified clinician."
)


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _reports_root() -> Path:
    settings = get_settings()
    root = Path(settings.REPORTS_DIR).resolve()
    root.mkdir(parents=True, exist_ok=True)
    return root


def _generate_report_code() -> str:
    stamp = utcnow().strftime("%Y%m%d")
    return f"RPT-{stamp}-{secrets.token_hex(3).upper()}"


def _compute_patient_data_signature(db: Session, patient_id: int) -> str:
    """Compute a deterministic fingerprint of all underlying patient records."""
    latest_assessment = (
        db.query(Assessment)
        .filter(Assessment.user_id == patient_id, Assessment.status == "completed")
        .order_by(Assessment.completed_at.desc(), Assessment.id.desc())
        .first()
    )
    assessment_count = (
        db.query(Assessment)
        .filter(Assessment.user_id == patient_id, Assessment.status == "completed")
        .count()
    )
    latest_mood = (
        db.query(MoodEntry)
        .filter(MoodEntry.user_id == patient_id)
        .order_by(MoodEntry.recorded_at.desc(), MoodEntry.id.desc())
        .first()
    )
    mood_count = db.query(MoodEntry).filter(MoodEntry.user_id == patient_id).count()

    consent = (
        db.query(UserConsentSetting)
        .filter(UserConsentSetting.user_id == patient_id)
        .first()
    )
    latest_memory = (
        db.query(ConversationMemory)
        .filter(
            ConversationMemory.user_id == patient_id,
            ConversationMemory.approved_by_user.is_(True),
        )
        .order_by(ConversationMemory.updated_at.desc(), ConversationMemory.id.desc())
        .first()
    )
    progress = get_progress_overview(db, patient_id, days=30)

    payload = {
        "assessment_count": assessment_count,
        "latest_assessment_id": latest_assessment.id if latest_assessment else None,
        "latest_assessment_at": (
            latest_assessment.completed_at.isoformat()
            if latest_assessment and latest_assessment.completed_at
            else None
        ),
        "mood_count": mood_count,
        "latest_mood_id": latest_mood.id if latest_mood else None,
        "latest_mood_at": latest_mood.recorded_at.isoformat() if latest_mood else None,
        "memory_enabled": bool(consent.memory_enabled) if consent else False,
        "latest_memory_id": latest_memory.id if latest_memory else None,
        "latest_memory_at": latest_memory.updated_at.isoformat() if latest_memory else None,
        "exercise_total": progress["exercise_summary"]["total"],
        "exercise_completed": progress["exercise_summary"]["completed"],
        "plans_count": len(progress["activity_plans"]),
    }
    raw = json.dumps(payload, sort_keys=True)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _build_report_payload(
    db: Session,
    patient: User,
    *,
    report_code: str,
    version: int,
    trigger_source: str,
    generated_at: datetime,
) -> Dict[str, Any]:
    """Assemble structured non-diagnostic report strictly from real database records."""
    completed_assessments = (
        db.query(Assessment)
        .filter(Assessment.user_id == patient.id, Assessment.status == "completed")
        .order_by(Assessment.completed_at.desc(), Assessment.id.desc())
        .all()
    )

    latest_phq9 = next((a for a in completed_assessments if a.assessment_type == "PHQ-9"), None)
    latest_gad7 = next((a for a in completed_assessments if a.assessment_type == "GAD-7"), None)

    def _serialize_assessment(a: Optional[Assessment]) -> Optional[Dict[str, Any]]:
        if a is None:
            return None
        return {
            "id": a.id,
            "assessment_type": a.assessment_type,
            "total_score": a.total_score,
            "severity_level": a.severity_level,
            "interpretation": a.interpretation,
            "item9_flagged": a.item9_flagged,
            "started_at": a.started_at.isoformat() if a.started_at else None,
            "completed_at": a.completed_at.isoformat() if a.completed_at else None,
        }

    # Mood analysis (never exposes private journal_text)
    all_moods = (
        db.query(MoodEntry)
        .filter(MoodEntry.user_id == patient.id)
        .order_by(MoodEntry.recorded_at.desc())
        .all()
    )
    cutoff_30 = utcnow() - timedelta(days=30)
    moods_30 = [
        m
        for m in all_moods
        if (m.recorded_at.replace(tzinfo=timezone.utc) if m.recorded_at.tzinfo is None else m.recorded_at) >= cutoff_30
    ]

    trigger_counts: Dict[str, int] = {}
    for m in moods_30:
        for trig in m.triggers or []:
            cleaned = str(trig).strip()
            if cleaned:
                trigger_counts[cleaned] = trigger_counts.get(cleaned, 0) + 1
    top_triggers = sorted(
        [{"trigger": k, "count": v} for k, v in trigger_counts.items()],
        key=lambda item: item["count"],
        reverse=True,
    )[:6]

    energies_30 = [m.energy_level for m in moods_30 if m.energy_level is not None]
    avg_all = round(sum(m.mood_score for m in all_moods) / len(all_moods), 2) if all_moods else None
    avg_30 = round(sum(m.mood_score for m in moods_30) / len(moods_30), 2) if moods_30 else None

    mood_analysis = {
        "total_entries": len(all_moods),
        "entries_last_30d": len(moods_30),
        "average_score_all_time": avg_all,
        "average_score_30d": avg_30,
        "min_score_30d": min((m.mood_score for m in moods_30), default=None),
        "max_score_30d": max((m.mood_score for m in moods_30), default=None),
        "average_energy_30d": round(sum(energies_30) / len(energies_30), 2) if energies_30 else None,
        "top_triggers": top_triggers,
        "recent_entries": [
            {
                "id": m.id,
                "mood_label": m.mood_label,
                "mood_score": m.mood_score,
                "energy_level": m.energy_level,
                "triggers": m.triggers or [],
                "recorded_at": m.recorded_at.isoformat(),
            }
            for m in all_moods[:20]
        ],
    }

    # Chatbot screening summaries (strictly consent-gated; never raw chat logs)
    consent = (
        db.query(UserConsentSetting)
        .filter(UserConsentSetting.user_id == patient.id)
        .first()
    )
    memory_enabled = bool(consent.memory_enabled) if consent else False
    total_conversations = (
        db.query(Conversation).filter(Conversation.user_id == patient.id).count()
    )
    safety_triggered_count = (
        db.query(Message)
        .filter(Message.user_id == patient.id, Message.is_safety_triggered.is_(True))
        .count()
    )

    approved_summaries: List[Dict[str, Any]] = []
    identified_themes: List[str] = []
    if memory_enabled:
        memories = (
            db.query(ConversationMemory)
            .filter(
                ConversationMemory.user_id == patient.id,
                ConversationMemory.approved_by_user.is_(True),
            )
            .order_by(ConversationMemory.updated_at.desc())
            .limit(8)
            .all()
        )
        theme_set: List[str] = []
        for mem in memories:
            concerns = [str(c).strip() for c in (mem.key_concerns or []) if str(c).strip()]
            for c in concerns:
                if c not in theme_set:
                    theme_set.append(c)
            approved_summaries.append(
                {
                    "id": mem.id,
                    "summary": mem.summary,
                    "key_concerns": concerns,
                    "updated_at": mem.updated_at.isoformat(),
                }
            )
        identified_themes = theme_set
        chatbot_notice = (
            "Includes only user-approved conversation memory summaries. Raw AI chat transcripts remain private."
            if approved_summaries
            else "Memory is enabled, but no conversation memory summaries have been saved yet."
        )
    else:
        chatbot_notice = (
            "Conversation memory summaries are not included because memory sharing is disabled by the patient. "
            "Raw AI chat transcripts remain private."
        )

    progress_overview = get_progress_overview(db, patient.id, days=30)
    weekly_summary = get_weekly_summary(db, patient.id)

    return {
        "is_diagnostic": False,
        "disclaimer": NON_DIAGNOSTIC_DISCLAIMER,
        "report_meta": {
            "report_code": report_code,
            "version": version,
            "trigger_source": trigger_source,
            "generated_at": generated_at.isoformat(),
        },
        "patient_details": {
            "patient_id": patient.id,
            "full_name": patient.full_name,
            "account_created_at": patient.created_at.isoformat() if patient.created_at else None,
        },
        "screening_summary": {
            "total_completed": len(completed_assessments),
            "phq9_count": sum(1 for a in completed_assessments if a.assessment_type == "PHQ-9"),
            "gad7_count": sum(1 for a in completed_assessments if a.assessment_type == "GAD-7"),
            "any_item9_flagged": any(a.item9_flagged for a in completed_assessments),
            "latest_phq9": _serialize_assessment(latest_phq9),
            "latest_gad7": _serialize_assessment(latest_gad7),
        },
        "assessment_history": [_serialize_assessment(a) for a in completed_assessments],
        "mood_analysis": mood_analysis,
        "chatbot_screening_summaries": {
            "total_conversations": total_conversations,
            "memory_consent_enabled": memory_enabled,
            "safety_triggered_count": safety_triggered_count,
            "identified_themes": identified_themes,
            "approved_summaries": approved_summaries,
            "notice": chatbot_notice,
        },
        "progress_history": {
            "days": progress_overview["days"],
            "exercise_summary": progress_overview["exercise_summary"],
            "recent_exercises": progress_overview["recent_exercises"],
            "activity_plans": progress_overview["activity_plans"],
            "observations": progress_overview["observations"],
            "weekly_summary": weekly_summary,
        },
    }


def _resolve_pdf_file(report: PatientMentalHealthReport) -> Optional[Path]:
    if not report.pdf_storage_path:
        return None
    root = _reports_root()
    candidate = (root / report.pdf_storage_path).resolve()
    try:
        candidate.relative_to(root)
    except ValueError:
        return None
    return candidate


def _write_pdf_for_report(report: PatientMentalHealthReport) -> None:
    root = _reports_root()
    patient_dir = root / f"patient_{report.patient_id}"
    patient_dir.mkdir(parents=True, exist_ok=True)
    rel_path = Path(f"patient_{report.patient_id}") / f"{report.report_code}.pdf"
    abs_path = (root / rel_path).resolve()
    pdf_bytes = generate_mental_health_report_pdf(report.report_data)
    abs_path.write_bytes(pdf_bytes)
    report.pdf_storage_path = rel_path.as_posix()
    report.pdf_size_bytes = len(pdf_bytes)


def get_or_generate_latest_report(
    db: Session,
    patient_id: int,
    *,
    trigger_source: str = "auto_sync",
    force_regenerate: bool = False,
) -> PatientMentalHealthReport:
    """
    Return the patient's latest report, automatically generating a new version
    if no report exists or if underlying patient records have changed.
    """
    patient = db.query(User).filter(User.id == patient_id, User.role == "user").first()
    if patient is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Patient account not found.",
        )

    latest = (
        db.query(PatientMentalHealthReport)
        .filter(PatientMentalHealthReport.patient_id == patient_id)
        .order_by(PatientMentalHealthReport.version.desc())
        .first()
    )
    signature = _compute_patient_data_signature(db, patient_id)

    if latest is not None and not force_regenerate and latest.data_signature == signature:
        pdf_file = _resolve_pdf_file(latest)
        if pdf_file is None or not pdf_file.exists():
            _write_pdf_for_report(latest)
            db.commit()
            db.refresh(latest)
        return latest

    next_version = (latest.version + 1) if latest else 1
    report_code = _generate_report_code()
    now = utcnow()
    report_data = _build_report_payload(
        db,
        patient,
        report_code=report_code,
        version=next_version,
        trigger_source=trigger_source,
        generated_at=now,
    )

    report = PatientMentalHealthReport(
        patient_id=patient.id,
        report_code=report_code,
        version=next_version,
        trigger_source=trigger_source,
        data_signature=signature,
        report_data=report_data,
        generated_at=now,
    )
    _write_pdf_for_report(report)
    db.add(report)
    db.flush()

    record_audit_log(
        db,
        actor_user_id=patient.id,
        target_user_id=patient.id,
        action="patient_mental_health_report_generated",
        resource_type="patient_report",
        resource_id=report.id,
        details={
            "report_code": report.report_code,
            "version": report.version,
            "trigger_source": trigger_source,
        },
    )
    db.commit()
    db.refresh(report)
    return report


def record_report_access(
    db: Session,
    *,
    report: Optional[PatientMentalHealthReport],
    patient_id: int,
    accessor: User,
    access_type: str,
    authorized: bool,
    details: Optional[Dict[str, Any]] = None,
) -> None:
    log = ReportAccessLog(
        report_id=report.id if report else None,
        patient_id=patient_id,
        accessor_user_id=accessor.id,
        accessor_role=accessor.role,
        access_type=access_type,
        authorized=authorized,
        details=details or {},
    )
    db.add(log)
    record_audit_log(
        db,
        actor_user_id=accessor.id,
        target_user_id=patient_id,
        action=f"report_{access_type}" if authorized else f"report_{access_type}_denied",
        resource_type="patient_report",
        resource_id=report.id if report else None,
        details={"authorized": authorized, **(details or {})},
    )
    db.commit()


def serialize_report_response(report: PatientMentalHealthReport) -> PatientMentalHealthReportResponse:
    pdf_file = _resolve_pdf_file(report)
    return PatientMentalHealthReportResponse(
        id=report.id,
        patient_id=report.patient_id,
        report_code=report.report_code,
        version=report.version,
        trigger_source=report.trigger_source,
        generated_at=report.generated_at,
        is_diagnostic=False,
        disclaimer=report.report_data.get("disclaimer", NON_DIAGNOSTIC_DISCLAIMER),
        pdf_available=bool(pdf_file and pdf_file.exists()),
        pdf_size_bytes=report.pdf_size_bytes,
        report_data=report.report_data,
    )


def list_patient_report_versions(db: Session, patient_id: int) -> List[ReportVersionItem]:
    rows = (
        db.query(PatientMentalHealthReport)
        .filter(PatientMentalHealthReport.patient_id == patient_id)
        .order_by(PatientMentalHealthReport.version.desc())
        .all()
    )
    items: List[ReportVersionItem] = []
    for r in rows:
        pdf_file = _resolve_pdf_file(r)
        items.append(
            ReportVersionItem(
                id=r.id,
                report_code=r.report_code,
                version=r.version,
                trigger_source=r.trigger_source,
                pdf_available=bool(pdf_file and pdf_file.exists()),
                pdf_size_bytes=r.pdf_size_bytes,
                generated_at=r.generated_at,
            )
        )
    return items


def list_patient_report_access_logs(db: Session, patient_id: int) -> List[ReportAccessLogItem]:
    logs = (
        db.query(ReportAccessLog)
        .filter(ReportAccessLog.patient_id == patient_id)
        .order_by(ReportAccessLog.accessed_at.desc())
        .limit(30)
        .all()
    )
    user_ids = {l.accessor_user_id for l in logs if l.accessor_user_id is not None}
    user_map = (
        {u.id: u.full_name for u in db.query(User).filter(User.id.in_(user_ids)).all()}
        if user_ids
        else {}
    )
    return [
        ReportAccessLogItem(
            id=l.id,
            report_id=l.report_id,
            accessor_user_id=l.accessor_user_id,
            accessor_name=user_map.get(l.accessor_user_id) if l.accessor_user_id else None,
            accessor_role=l.accessor_role,
            access_type=l.access_type,
            authorized=l.authorized,
            accessed_at=l.accessed_at,
        )
        for l in logs
    ]


def get_report_pdf_bytes_for_report(
    db: Session,
    report: PatientMentalHealthReport,
) -> Tuple[bytes, str]:
    pdf_file = _resolve_pdf_file(report)
    if pdf_file is None or not pdf_file.exists():
        _write_pdf_for_report(report)
        db.commit()
        db.refresh(report)
        pdf_file = _resolve_pdf_file(report)
    if pdf_file is None or not pdf_file.exists():
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Generated PDF file could not be read.",
        )
    return pdf_file.read_bytes(), f"{report.report_code}.pdf"


def list_therapist_connected_patient_reports(
    db: Session,
    therapist: User,
) -> List[TherapistPatientReportSummary]:
    conns = (
        db.query(TherapistConnection)
        .filter(
            TherapistConnection.therapist_id == therapist.id,
            TherapistConnection.status == "accepted",
        )
        .order_by(TherapistConnection.updated_at.desc())
        .all()
    )
    summaries: List[TherapistPatientReportSummary] = []
    for conn in conns:
        patient = db.query(User).filter(User.id == conn.patient_id).first()
        if not patient:
            continue
        report = get_or_generate_latest_report(
            db, patient.id, trigger_source="therapist_dashboard_sync"
        )
        screening = report.report_data.get("screening_summary", {})
        phq9 = screening.get("latest_phq9")
        gad7 = screening.get("latest_gad7")
        mood_analysis = report.report_data.get("mood_analysis", {})

        # Strictly gate sensitive clinical screening details behind explicit consent
        can_view_report = bool(conn.share_full_report)
        summaries.append(
            TherapistPatientReportSummary(
                connection_id=conn.id,
                patient_id=patient.id,
                patient_name=patient.full_name,
                connected_at=conn.responded_at or conn.requested_at,
                share_assessments=conn.share_assessments,
                share_mood_summary=conn.share_mood_summary,
                share_full_report=conn.share_full_report,
                report_ready=True,
                latest_report_code=report.report_code if can_view_report else None,
                latest_report_version=report.version if can_view_report else None,
                latest_report_generated_at=report.generated_at if can_view_report else None,
                latest_phq9_score=(
                    phq9.get("total_score")
                    if (can_view_report or conn.share_assessments) and phq9
                    else None
                ),
                latest_phq9_severity=(
                    phq9.get("severity_level")
                    if (can_view_report or conn.share_assessments) and phq9
                    else None
                ),
                latest_gad7_score=(
                    gad7.get("total_score")
                    if (can_view_report or conn.share_assessments) and gad7
                    else None
                ),
                latest_gad7_severity=(
                    gad7.get("severity_level")
                    if (can_view_report or conn.share_assessments) and gad7
                    else None
                ),
                item9_flagged=(
                    bool(screening.get("any_item9_flagged"))
                    if (can_view_report or conn.share_assessments)
                    else False
                ),
                recent_mood_average=(
                    mood_analysis.get("average_score_30d")
                    if (can_view_report or conn.share_mood_summary)
                    else None
                ),
            )
        )
    return summaries


def get_therapist_authorized_connection(
    db: Session,
    connection_id: int,
    therapist: User,
) -> TherapistConnection:
    conn = (
        db.query(TherapistConnection)
        .filter(TherapistConnection.id == connection_id)
        .first()
    )
    if conn is None or conn.therapist_id != therapist.id:
        if conn is not None:
            record_report_access(
                db,
                report=None,
                patient_id=conn.patient_id,
                accessor=therapist,
                access_type="view",
                authorized=False,
                details={"reason": "therapist_not_assigned", "connection_id": connection_id},
            )
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Connected patient not found.",
        )
    if conn.status != "accepted":
        record_report_access(
            db,
            report=None,
            patient_id=conn.patient_id,
            accessor=therapist,
            access_type="view",
            authorized=False,
            details={"reason": f"connection_status_{conn.status}", "connection_id": connection_id},
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Patient report is accessible only after the connection request is accepted.",
        )
    return conn


def get_patient_report_for_therapist(
    db: Session,
    connection_id: int,
    therapist: User,
) -> TherapistPatientReportEnvelope:
    conn = get_therapist_authorized_connection(db, connection_id, therapist)
    patient = db.query(User).filter(User.id == conn.patient_id).first()
    if patient is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Patient not found.")

    report = get_or_generate_latest_report(
        db, patient.id, trigger_source="therapist_access"
    )

    consent_payload = {
        "share_assessments": conn.share_assessments,
        "share_mood_summary": conn.share_mood_summary,
        "share_full_report": conn.share_full_report,
        "consent_updated_at": conn.consent_updated_at.isoformat() if conn.consent_updated_at else None,
    }

    if not conn.share_full_report:
        record_report_access(
            db,
            report=report,
            patient_id=patient.id,
            accessor=therapist,
            access_type="view",
            authorized=False,
            details={"reason": "patient_consent_not_granted", "connection_id": conn.id},
        )
        return TherapistPatientReportEnvelope(
            connection_id=conn.id,
            patient_id=patient.id,
            patient_name=patient.full_name,
            connected_at=conn.responded_at or conn.requested_at,
            consent=consent_payload,
            report_available=False,
            report=None,
            access_notice=(
                "The patient's mental health screening report has been generated, but full report "
                "sharing consent has not been enabled by the patient yet."
            ),
        )

    record_report_access(
        db,
        report=report,
        patient_id=patient.id,
        accessor=therapist,
        access_type="view",
        authorized=True,
        details={"connection_id": conn.id, "report_code": report.report_code},
    )

    return TherapistPatientReportEnvelope(
        connection_id=conn.id,
        patient_id=patient.id,
        patient_name=patient.full_name,
        connected_at=conn.responded_at or conn.requested_at,
        consent=consent_payload,
        report_available=True,
        report=serialize_report_response(report),
        access_notice=(
            "Authorized non-diagnostic screening report. Private AI chat transcripts and "
            "emergency contacts remain strictly private."
        ),
    )


def download_patient_report_pdf_for_therapist(
    db: Session,
    connection_id: int,
    therapist: User,
) -> Tuple[bytes, str]:
    conn = get_therapist_authorized_connection(db, connection_id, therapist)
    report = get_or_generate_latest_report(
        db, conn.patient_id, trigger_source="therapist_pdf_download"
    )
    if not conn.share_full_report:
        record_report_access(
            db,
            report=report,
            patient_id=conn.patient_id,
            accessor=therapist,
            access_type="download_pdf",
            authorized=False,
            details={"reason": "patient_consent_not_granted", "connection_id": conn.id},
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Patient has not authorized full mental health report sharing.",
        )

    pdf_bytes, filename = get_report_pdf_bytes_for_report(db, report)
    record_report_access(
        db,
        report=report,
        patient_id=conn.patient_id,
        accessor=therapist,
        access_type="download_pdf",
        authorized=True,
        details={"connection_id": conn.id, "report_code": report.report_code},
    )
    return pdf_bytes, filename
