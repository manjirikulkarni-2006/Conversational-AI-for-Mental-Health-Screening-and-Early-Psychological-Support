from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.security import get_current_user, require_patient, require_therapist
from app.database.database import get_db
from app.database.models import (
    AppointmentRequest,
    Assessment,
    MoodEntry,
    ReportShare,
    TherapistConnection,
    TherapistMessage,
    TherapistProfile,
    TherapyReport,
    User,
)
from app.schemas.therapists import (
    AppointmentCreateRequest,
    AppointmentResponse,
    AppointmentUpdateRequest,
    ConnectionPermissionsUpdate,
    ConnectionRequestCreate,
    ConnectionRespondRequest,
    TherapistMessageCreate,
    TherapistMessageResponse,
    TherapistProfileUpdate,
    TherapistPublicResponse,
    TherapistVerificationSubmitRequest,
)

router = APIRouter(prefix="/therapists", tags=["Therapists & Care Connections"])


def _ensure_therapist_profile(db: Session, therapist_user_id: int) -> TherapistProfile:
    profile = (
        db.query(TherapistProfile)
        .filter(TherapistProfile.user_id == therapist_user_id)
        .first()
    )
    if profile is None:
        profile = TherapistProfile(user_id=therapist_user_id)
        db.add(profile)
        db.commit()
        db.refresh(profile)
    return profile


def _can_see_contact(profile: TherapistProfile, connection: Optional[TherapistConnection]) -> bool:
    if not profile.contact_phone or not profile.contact_phone.strip():
        return False
    vis = profile.contact_visibility or "hidden"
    if vis == "public":
        return True
    if vis == "connected_patients" and connection is not None and connection.status == "accepted":
        return True
    return False


def _serialize_public_therapist(
    user: User,
    profile: TherapistProfile,
    connection: Optional[TherapistConnection] = None,
) -> TherapistPublicResponse:
    contact_visible = _can_see_contact(profile, connection)
    return TherapistPublicResponse(
        user_id=user.id,
        full_name=user.full_name,
        qualifications=profile.qualifications or "",
        specializations=profile.specializations or [],
        bio=profile.bio or "",
        years_experience=profile.years_experience or 0,
        languages=profile.languages or ["English"],
        verification_status=profile.verification_status or "unverified",
        availability_status=profile.availability_status or "available",
        availability_hours=profile.availability_hours or "",
        is_accepting_patients=bool(profile.is_accepting_patients),
        contact_visible=contact_visible,
        contact_country_code=profile.contact_country_code if contact_visible else None,
        contact_phone=profile.contact_phone if contact_visible else None,
        connection_id=connection.id if connection else None,
        connection_status=connection.status if connection else None,
    )


def _serialize_appointment(appt: AppointmentRequest, db: Session) -> AppointmentResponse:
    patient = db.query(User).filter(User.id == appt.patient_id).first()
    therapist = db.query(User).filter(User.id == appt.therapist_id).first()
    return AppointmentResponse(
        id=appt.id,
        connection_id=appt.connection_id,
        patient_id=appt.patient_id,
        patient_name=patient.full_name if patient else "Patient",
        therapist_id=appt.therapist_id,
        therapist_name=therapist.full_name if therapist else "Therapist",
        preferred_datetime=appt.preferred_datetime,
        appointment_type=appt.appointment_type,
        notes=appt.notes,
        status=appt.status,
        therapist_response_note=appt.therapist_response_note,
        created_at=appt.created_at,
        updated_at=appt.updated_at,
    )


# ---------------------------------------------------------------------------
# Patient-Side Discovery, Connections, Permissions & Contact
# ---------------------------------------------------------------------------


@router.get("/discover", response_model=List[TherapistPublicResponse])
def discover_therapists(
    search: Optional[str] = Query(None),
    specialization: Optional[str] = Query(None),
    availability: Optional[str] = Query(None),
    verified_only: bool = Query(False),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """List real registered therapist accounts with voluntary contact visibility enforcement."""
    therapists = (
        db.query(User)
        .filter(User.role == "therapist", User.is_active.is_(True))
        .order_by(User.full_name.asc())
        .all()
    )

    my_conns = (
        db.query(TherapistConnection)
        .filter(TherapistConnection.patient_id == current_user.id)
        .all()
    )
    conn_map = {c.therapist_id: c for c in my_conns}

    results: List[TherapistPublicResponse] = []
    for t_user in therapists:
        profile = _ensure_therapist_profile(db, t_user.id)
        if verified_only and profile.verification_status != "verified":
            continue
        if availability and availability != "all" and profile.availability_status != availability:
            continue
        if specialization and specialization.strip():
            spec_q = specialization.strip().lower()
            specs = [str(s).lower() for s in (profile.specializations or [])]
            if not any(spec_q in s for s in specs):
                continue
        if search and search.strip():
            q = search.strip().lower()
            haystack = " ".join(
                [
                    t_user.full_name,
                    profile.qualifications or "",
                    profile.bio or "",
                    " ".join(profile.specializations or []),
                ]
            ).lower()
            if q not in haystack:
                continue
        results.append(_serialize_public_therapist(t_user, profile, conn_map.get(t_user.id)))

    return results


@router.get("/my-connections")
def list_my_connections(
    current_user: User = Depends(require_patient),
    db: Session = Depends(get_db),
) -> List[Dict[str, Any]]:
    conns = (
        db.query(TherapistConnection)
        .filter(TherapistConnection.patient_id == current_user.id)
        .order_by(TherapistConnection.updated_at.desc())
        .all()
    )
    out: List[Dict[str, Any]] = []
    for c in conns:
        t_user = db.query(User).filter(User.id == c.therapist_id).first()
        if not t_user:
            continue
        profile = _ensure_therapist_profile(db, t_user.id)
        unread_count = (
            db.query(TherapistMessage)
            .filter(
                TherapistMessage.connection_id == c.id,
                TherapistMessage.recipient_id == current_user.id,
                TherapistMessage.is_read.is_(False),
            )
            .count()
        )
        last_msg = (
            db.query(TherapistMessage)
            .filter(TherapistMessage.connection_id == c.id)
            .order_by(TherapistMessage.created_at.desc())
            .first()
        )
        out.append(
            {
                "connection_id": c.id,
                "status": c.status,
                "request_note": c.request_note,
                "share_screening_summary": c.share_screening_summary,
                "share_mood_summary": c.share_mood_summary,
                "responded_at": c.responded_at.isoformat() if c.responded_at else None,
                "created_at": c.created_at.isoformat(),
                "unread_count": unread_count,
                "last_message": (
                    {
                        "content": last_msg.content,
                        "sender_id": last_msg.sender_id,
                        "created_at": last_msg.created_at.isoformat(),
                    }
                    if last_msg
                    else None
                ),
                "therapist": _serialize_public_therapist(t_user, profile, c).model_dump(),
            }
        )
    return out


@router.post("/connections/request", status_code=status.HTTP_201_CREATED)
def request_therapist_connection(
    payload: ConnectionRequestCreate,
    current_user: User = Depends(require_patient),
    db: Session = Depends(get_db),
):
    therapist = (
        db.query(User)
        .filter(
            User.id == payload.therapist_id,
            User.role == "therapist",
            User.is_active.is_(True),
        )
        .first()
    )
    if therapist is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Therapist not found.")
    if therapist.id == current_user.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot connect with yourself.",
        )

    profile = _ensure_therapist_profile(db, therapist.id)
    if not profile.is_accepting_patients:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This therapist is not currently accepting new connection requests.",
        )

    existing = (
        db.query(TherapistConnection)
        .filter(
            TherapistConnection.patient_id == current_user.id,
            TherapistConnection.therapist_id == therapist.id,
        )
        .first()
    )
    if existing:
        if existing.status in ("pending", "accepted"):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Connection request is already {existing.status}.",
            )
        existing.status = "pending"
        existing.request_note = payload.request_note.strip() if payload.request_note else None
        existing.share_screening_summary = payload.share_screening_summary
        existing.share_mood_summary = payload.share_mood_summary
        existing.responded_at = None
        db.commit()
        db.refresh(existing)
        conn = existing
    else:
        conn = TherapistConnection(
            patient_id=current_user.id,
            therapist_id=therapist.id,
            status="pending",
            request_note=payload.request_note.strip() if payload.request_note else None,
            share_screening_summary=payload.share_screening_summary,
            share_mood_summary=payload.share_mood_summary,
        )
        db.add(conn)
        db.commit()
        db.refresh(conn)

    return {
        "connection_id": conn.id,
        "status": conn.status,
        "therapist_id": therapist.id,
        "therapist_name": therapist.full_name,
    }


@router.put("/connections/{connection_id}/permissions")
def update_connection_permissions(
    connection_id: int,
    payload: ConnectionPermissionsUpdate,
    current_user: User = Depends(require_patient),
    db: Session = Depends(get_db),
):
    conn = (
        db.query(TherapistConnection)
        .filter(
            TherapistConnection.id == connection_id,
            TherapistConnection.patient_id == current_user.id,
        )
        .first()
    )
    if conn is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Connection not found.")

    if payload.share_screening_summary is not None:
        conn.share_screening_summary = payload.share_screening_summary
    if payload.share_mood_summary is not None:
        conn.share_mood_summary = payload.share_mood_summary
    if payload.status == "ended":
        conn.status = "ended"

    db.commit()
    db.refresh(conn)
    return {
        "connection_id": conn.id,
        "status": conn.status,
        "share_screening_summary": conn.share_screening_summary,
        "share_mood_summary": conn.share_mood_summary,
    }


# ---------------------------------------------------------------------------
# Dedicated Therapist Dashboard Endpoints (Strictly role == 'therapist')
# ---------------------------------------------------------------------------


@router.get("/dashboard/overview")
def get_therapist_dashboard_overview(
    current_user: User = Depends(require_therapist),
    db: Session = Depends(get_db),
):
    profile = _ensure_therapist_profile(db, current_user.id)

    connected_count = (
        db.query(TherapistConnection)
        .filter(
            TherapistConnection.therapist_id == current_user.id,
            TherapistConnection.status == "accepted",
        )
        .count()
    )
    pending_requests = (
        db.query(TherapistConnection)
        .filter(
            TherapistConnection.therapist_id == current_user.id,
            TherapistConnection.status == "pending",
        )
        .order_by(TherapistConnection.created_at.desc())
        .all()
    )
    unread_messages_count = (
        db.query(TherapistMessage)
        .filter(
            TherapistMessage.recipient_id == current_user.id,
            TherapistMessage.is_read.is_(False),
        )
        .count()
    )
    shared_reports_count = (
        db.query(ReportShare)
        .filter(
            ReportShare.therapist_id == current_user.id,
            ReportShare.consent_confirmed.is_(True),
            ReportShare.revoked_at.is_(None),
        )
        .count()
    )
    pending_appointments_count = (
        db.query(AppointmentRequest)
        .filter(
            AppointmentRequest.therapist_id == current_user.id,
            AppointmentRequest.status == "requested",
        )
        .count()
    )

    pending_list = []
    for req in pending_requests[:5]:
        p_user = db.query(User).filter(User.id == req.patient_id).first()
        pending_list.append(
            {
                "connection_id": req.id,
                "patient_id": req.patient_id,
                "patient_name": p_user.full_name if p_user else "Patient",
                "request_note": req.request_note,
                "created_at": req.created_at.isoformat(),
            }
        )

    return {
        "therapist": {
            "id": current_user.id,
            "full_name": current_user.full_name,
            "email": current_user.email,
            "verification_status": profile.verification_status,
            "availability_status": profile.availability_status,
            "availability_hours": profile.availability_hours,
        },
        "stats": {
            "connected_patients": connected_count,
            "pending_requests": len(pending_requests),
            "unread_messages": unread_messages_count,
            "shared_reports": shared_reports_count,
            "pending_appointments": pending_appointments_count,
        },
        "recent_pending_requests": pending_list,
    }


@router.get("/dashboard/profile")
def get_therapist_own_profile(
    current_user: User = Depends(require_therapist),
    db: Session = Depends(get_db),
):
    profile = _ensure_therapist_profile(db, current_user.id)
    return {
        "user_id": current_user.id,
        "full_name": current_user.full_name,
        "email": current_user.email,
        "qualifications": profile.qualifications,
        "specializations": profile.specializations or [],
        "bio": profile.bio,
        "license_number": profile.license_number,
        "issuing_authority": profile.issuing_authority,
        "years_experience": profile.years_experience,
        "languages": profile.languages or ["English"],
        "verification_status": profile.verification_status,
        "verification_submitted_at": (
            profile.verification_submitted_at.isoformat() if profile.verification_submitted_at else None
        ),
        "verified_at": profile.verified_at.isoformat() if profile.verified_at else None,
        "verification_notes": profile.verification_notes,
        "availability_status": profile.availability_status,
        "availability_hours": profile.availability_hours,
        "contact_country_code": profile.contact_country_code,
        "contact_phone": profile.contact_phone,
        "contact_visibility": profile.contact_visibility,
        "is_accepting_patients": profile.is_accepting_patients,
    }


@router.put("/dashboard/profile")
def update_therapist_own_profile(
    payload: TherapistProfileUpdate,
    current_user: User = Depends(require_therapist),
    db: Session = Depends(get_db),
):
    profile = _ensure_therapist_profile(db, current_user.id)

    if payload.qualifications is not None:
        profile.qualifications = payload.qualifications.strip()
    if payload.specializations is not None:
        profile.specializations = [s.strip() for s in payload.specializations if s and s.strip()]
    if payload.bio is not None:
        profile.bio = payload.bio.strip()
    if payload.license_number is not None:
        profile.license_number = payload.license_number.strip() or None
    if payload.issuing_authority is not None:
        profile.issuing_authority = payload.issuing_authority.strip() or None
    if payload.years_experience is not None:
        profile.years_experience = payload.years_experience
    if payload.languages is not None:
        profile.languages = [l.strip() for l in payload.languages if l and l.strip()] or ["English"]
    if payload.availability_status is not None:
        profile.availability_status = payload.availability_status
    if payload.availability_hours is not None:
        profile.availability_hours = payload.availability_hours.strip()
    if payload.contact_country_code is not None:
        profile.contact_country_code = payload.contact_country_code.strip()
    if payload.contact_phone is not None:
        profile.contact_phone = payload.contact_phone.strip() or None
    if payload.contact_visibility is not None:
        profile.contact_visibility = payload.contact_visibility
    if payload.is_accepting_patients is not None:
        profile.is_accepting_patients = payload.is_accepting_patients

    db.commit()
    db.refresh(profile)
    return get_therapist_own_profile(current_user=current_user, db=db)


@router.post("/dashboard/profile/submit-verification")
def submit_therapist_verification(
    payload: TherapistVerificationSubmitRequest,
    current_user: User = Depends(require_therapist),
    db: Session = Depends(get_db),
):
    """Genuine credential verification submission workflow."""
    profile = _ensure_therapist_profile(db, current_user.id)
    profile.qualifications = payload.qualifications.strip()
    profile.license_number = payload.license_number.strip()
    profile.issuing_authority = payload.issuing_authority.strip()
    profile.verification_notes = payload.verification_notes.strip() if payload.verification_notes else None
    profile.verification_status = "pending_review"
    profile.verification_submitted_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(profile)
    return get_therapist_own_profile(current_user=current_user, db=db)


@router.get("/dashboard/requests")
def list_therapist_connection_requests(
    current_user: User = Depends(require_therapist),
    db: Session = Depends(get_db),
):
    conns = (
        db.query(TherapistConnection)
        .filter(
            TherapistConnection.therapist_id == current_user.id,
            TherapistConnection.status == "pending",
        )
        .order_by(TherapistConnection.created_at.desc())
        .all()
    )
    out = []
    for c in conns:
        p = db.query(User).filter(User.id == c.patient_id).first()
        out.append(
            {
                "connection_id": c.id,
                "patient_id": c.patient_id,
                "patient_name": p.full_name if p else "Patient",
                "patient_email": p.email if p else "",
                "status": c.status,
                "request_note": c.request_note,
                "share_screening_summary": c.share_screening_summary,
                "share_mood_summary": c.share_mood_summary,
                "created_at": c.created_at.isoformat(),
            }
        )
    return out


@router.post("/dashboard/requests/{connection_id}/respond")
def respond_to_connection_request(
    connection_id: int,
    payload: ConnectionRespondRequest,
    current_user: User = Depends(require_therapist),
    db: Session = Depends(get_db),
):
    conn = (
        db.query(TherapistConnection)
        .filter(
            TherapistConnection.id == connection_id,
            TherapistConnection.therapist_id == current_user.id,
        )
        .first()
    )
    if conn is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Connection request not found.",
        )
    if conn.status != "pending":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot respond to connection that is already '{conn.status}'.",
        )

    conn.status = "accepted" if payload.action == "accept" else "rejected"
    conn.responded_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(conn)
    return {
        "connection_id": conn.id,
        "status": conn.status,
        "responded_at": conn.responded_at.isoformat(),
    }


@router.get("/dashboard/patients")
def list_therapist_patients(
    current_user: User = Depends(require_therapist),
    db: Session = Depends(get_db),
):
    conns = (
        db.query(TherapistConnection)
        .filter(
            TherapistConnection.therapist_id == current_user.id,
            TherapistConnection.status == "accepted",
        )
        .order_by(TherapistConnection.updated_at.desc())
        .all()
    )
    patients = []
    for c in conns:
        p = db.query(User).filter(User.id == c.patient_id).first()
        if not p:
            continue
        unread_count = (
            db.query(TherapistMessage)
            .filter(
                TherapistMessage.connection_id == c.id,
                TherapistMessage.recipient_id == current_user.id,
                TherapistMessage.is_read.is_(False),
            )
            .count()
        )
        last_msg = (
            db.query(TherapistMessage)
            .filter(TherapistMessage.connection_id == c.id)
            .order_by(TherapistMessage.created_at.desc())
            .first()
        )
        shared_reports_count = (
            db.query(ReportShare)
            .filter(
                ReportShare.patient_id == p.id,
                ReportShare.therapist_id == current_user.id,
                ReportShare.consent_confirmed.is_(True),
                ReportShare.revoked_at.is_(None),
            )
            .count()
        )
        patients.append(
            {
                "connection_id": c.id,
                "patient_id": p.id,
                "patient_name": p.full_name,
                "patient_email": p.email,
                "status": c.status,
                "connected_at": (c.responded_at or c.created_at).isoformat(),
                "unread_count": unread_count,
                "last_message": (
                    {
                        "content": last_msg.content,
                        "sender_id": last_msg.sender_id,
                        "created_at": last_msg.created_at.isoformat(),
                    }
                    if last_msg
                    else None
                ),
                "share_screening_summary": c.share_screening_summary,
                "share_mood_summary": c.share_mood_summary,
                "shared_reports_count": shared_reports_count,
            }
        )
    return patients


@router.get("/dashboard/patients/{patient_id}")
def get_authorized_patient_details(
    patient_id: int,
    current_user: User = Depends(require_therapist),
    db: Session = Depends(get_db),
):
    """
    Return ONLY explicitly authorized information for an accepted connected patient.
    NEVER exposes emergency contacts, private journals, or AI conversation histories.
    """
    conn = (
        db.query(TherapistConnection)
        .filter(
            TherapistConnection.patient_id == patient_id,
            TherapistConnection.therapist_id == current_user.id,
            TherapistConnection.status == "accepted",
        )
        .first()
    )
    if conn is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not connected with this patient.",
        )

    patient = db.query(User).filter(User.id == patient_id).first()
    if patient is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Patient not found.")

    # Shared reports explicitly consented to this therapist
    shares = (
        db.query(ReportShare)
        .filter(
            ReportShare.patient_id == patient_id,
            ReportShare.therapist_id == current_user.id,
            ReportShare.consent_confirmed.is_(True),
            ReportShare.revoked_at.is_(None),
        )
        .order_by(ReportShare.shared_at.desc())
        .all()
    )
    shared_reports = []
    for sh in shares:
        rep = db.query(TherapyReport).filter(TherapyReport.id == sh.report_id).first()
        if rep:
            shared_reports.append(
                {
                    "share_id": sh.id,
                    "report_id": rep.id,
                    "title": rep.title,
                    "date_from": rep.date_from.isoformat(),
                    "date_to": rep.date_to.isoformat(),
                    "shared_at": sh.shared_at.isoformat(),
                    "patient_note": sh.patient_note,
                }
            )

    approved_screenings = None
    if conn.share_screening_summary:
        assessments = (
            db.query(Assessment)
            .filter(Assessment.user_id == patient_id, Assessment.status == "completed")
            .order_by(Assessment.completed_at.desc())
            .limit(10)
            .all()
        )
        approved_screenings = [
            {
                "id": a.id,
                "assessment_type": a.assessment_type,
                "total_score": a.total_score,
                "severity_level": a.severity_level,
                "item9_flagged": a.item9_flagged,
                "completed_at": a.completed_at.isoformat() if a.completed_at else None,
                "note": "Non-diagnostic self-report screening summary.",
            }
            for a in assessments
        ]

    approved_mood_summary = None
    if conn.share_mood_summary:
        moods = (
            db.query(MoodEntry)
            .filter(MoodEntry.user_id == patient_id)
            .order_by(MoodEntry.recorded_at.desc())
            .limit(14)
            .all()
        )
        # Strictly exclude private journal_text!
        approved_mood_summary = [
            {
                "id": m.id,
                "mood_label": m.mood_label,
                "mood_score": m.mood_score,
                "energy_level": m.energy_level,
                "recorded_at": m.recorded_at.isoformat(),
            }
            for m in moods
        ]

    return {
        "connection_id": conn.id,
        "patient": {
            "id": patient.id,
            "full_name": patient.full_name,
            "email": patient.email,
        },
        "permissions": {
            "share_screening_summary": conn.share_screening_summary,
            "share_mood_summary": conn.share_mood_summary,
        },
        "shared_reports": shared_reports,
        "approved_screenings": approved_screenings,
        "approved_mood_summary": approved_mood_summary,
        "privacy_notice": "Private journals, emergency contacts, and AI conversations are strictly withheld unless explicitly included in a shared report.",
    }


@router.get("/dashboard/shared-reports")
def list_therapist_shared_reports(
    current_user: User = Depends(require_therapist),
    db: Session = Depends(get_db),
):
    shares = (
        db.query(ReportShare)
        .filter(
            ReportShare.therapist_id == current_user.id,
            ReportShare.consent_confirmed.is_(True),
            ReportShare.revoked_at.is_(None),
        )
        .order_by(ReportShare.shared_at.desc())
        .all()
    )
    out = []
    for sh in shares:
        rep = db.query(TherapyReport).filter(TherapyReport.id == sh.report_id).first()
        patient = db.query(User).filter(User.id == sh.patient_id).first()
        if not rep:
            continue
        out.append(
            {
                "share_id": sh.id,
                "report_id": rep.id,
                "title": rep.title,
                "patient_id": sh.patient_id,
                "patient_name": patient.full_name if patient else "Patient",
                "date_from": rep.date_from.isoformat(),
                "date_to": rep.date_to.isoformat(),
                "included_sections": rep.included_sections or [],
                "shared_at": sh.shared_at.isoformat(),
                "consent_confirmed_at": sh.consent_confirmed_at.isoformat(),
                "patient_note": sh.patient_note,
            }
        )
    return out


@router.get("/dashboard/appointments", response_model=List[AppointmentResponse])
def list_therapist_appointments(
    current_user: User = Depends(require_therapist),
    db: Session = Depends(get_db),
):
    appts = (
        db.query(AppointmentRequest)
        .filter(AppointmentRequest.therapist_id == current_user.id)
        .order_by(AppointmentRequest.created_at.desc())
        .all()
    )
    return [_serialize_appointment(a, db) for a in appts]


# ---------------------------------------------------------------------------
# Authorized Messaging & Appointments (Patient <-> Connected Therapist)
# ---------------------------------------------------------------------------


def _get_authorized_connection(
    db: Session,
    connection_id: int,
    user_id: int,
    require_accepted: bool = True,
) -> TherapistConnection:
    conn = db.query(TherapistConnection).filter(TherapistConnection.id == connection_id).first()
    if conn is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Connection not found.")
    if user_id not in (conn.patient_id, conn.therapist_id):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not authorized to access this conversation.",
        )
    if require_accepted and conn.status != "accepted":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Messaging and appointments are available only after the therapist accepts the connection.",
        )
    return conn


@router.get("/connections/{connection_id}/messages", response_model=List[TherapistMessageResponse])
def get_connection_messages(
    connection_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    conn = _get_authorized_connection(db, connection_id, current_user.id, require_accepted=True)

    # Mark incoming unread messages as read
    now = datetime.now(timezone.utc)
    unread_rows = (
        db.query(TherapistMessage)
        .filter(
            TherapistMessage.connection_id == conn.id,
            TherapistMessage.recipient_id == current_user.id,
            TherapistMessage.is_read.is_(False),
        )
        .all()
    )
    if unread_rows:
        for row in unread_rows:
            row.is_read = True
            row.read_at = now
        db.commit()

    messages = (
        db.query(TherapistMessage)
        .filter(TherapistMessage.connection_id == conn.id)
        .order_by(TherapistMessage.created_at.asc())
        .all()
    )

    user_cache: Dict[int, User] = {}
    out: List[TherapistMessageResponse] = []
    for msg in messages:
        if msg.sender_id not in user_cache:
            user_cache[msg.sender_id] = db.query(User).filter(User.id == msg.sender_id).first()
        sender = user_cache[msg.sender_id]
        out.append(
            TherapistMessageResponse(
                id=msg.id,
                connection_id=msg.connection_id,
                sender_id=msg.sender_id,
                sender_name=sender.full_name if sender else "User",
                sender_role=sender.role if sender else "user",
                recipient_id=msg.recipient_id,
                content=msg.content,
                is_read=msg.is_read,
                read_at=msg.read_at,
                created_at=msg.created_at,
            )
        )
    return out


@router.post(
    "/connections/{connection_id}/messages",
    response_model=TherapistMessageResponse,
    status_code=status.HTTP_201_CREATED,
)
def send_connection_message(
    connection_id: int,
    payload: TherapistMessageCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    conn = _get_authorized_connection(db, connection_id, current_user.id, require_accepted=True)
    recipient_id = conn.therapist_id if current_user.id == conn.patient_id else conn.patient_id

    msg = TherapistMessage(
        connection_id=conn.id,
        sender_id=current_user.id,
        recipient_id=recipient_id,
        content=payload.content,
        is_read=False,
    )
    db.add(msg)
    conn.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(msg)

    return TherapistMessageResponse(
        id=msg.id,
        connection_id=msg.connection_id,
        sender_id=msg.sender_id,
        sender_name=current_user.full_name,
        sender_role=current_user.role,
        recipient_id=msg.recipient_id,
        content=msg.content,
        is_read=msg.is_read,
        read_at=msg.read_at,
        created_at=msg.created_at,
    )


@router.get("/connections/{connection_id}/appointments", response_model=List[AppointmentResponse])
def list_connection_appointments(
    connection_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    conn = _get_authorized_connection(db, connection_id, current_user.id, require_accepted=True)
    appts = (
        db.query(AppointmentRequest)
        .filter(AppointmentRequest.connection_id == conn.id)
        .order_by(AppointmentRequest.created_at.desc())
        .all()
    )
    return [_serialize_appointment(a, db) for a in appts]


@router.post(
    "/connections/{connection_id}/appointments",
    response_model=AppointmentResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_appointment_request(
    connection_id: int,
    payload: AppointmentCreateRequest,
    current_user: User = Depends(require_patient),
    db: Session = Depends(get_db),
):
    conn = _get_authorized_connection(db, connection_id, current_user.id, require_accepted=True)
    appt = AppointmentRequest(
        connection_id=conn.id,
        patient_id=current_user.id,
        therapist_id=conn.therapist_id,
        preferred_datetime=payload.preferred_datetime.strip(),
        appointment_type=payload.appointment_type,
        notes=payload.notes.strip() if payload.notes else None,
        status="requested",
    )
    db.add(appt)
    db.commit()
    db.refresh(appt)
    return _serialize_appointment(appt, db)


@router.put("/appointments/{appointment_id}", response_model=AppointmentResponse)
def update_appointment_status(
    appointment_id: int,
    payload: AppointmentUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    appt = db.query(AppointmentRequest).filter(AppointmentRequest.id == appointment_id).first()
    if appt is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Appointment request not found.")
    if current_user.id not in (appt.patient_id, appt.therapist_id):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized.")

    if payload.status in ("confirmed", "declined"):
        if current_user.id != appt.therapist_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only the therapist can confirm or decline an appointment.",
            )
    elif payload.status == "cancelled":
        if current_user.id != appt.patient_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only the patient can cancel an appointment request.",
            )

    appt.status = payload.status
    if payload.therapist_response_note is not None and current_user.id == appt.therapist_id:
        appt.therapist_response_note = payload.therapist_response_note.strip() or None
    db.commit()
    db.refresh(appt)
    return _serialize_appointment(appt, db)
