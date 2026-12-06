from datetime import datetime, timezone
from typing import Any, Dict, List

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.security import (
    get_current_patient_user,
    get_current_therapist_user,
    get_current_user,
)
from app.database.database import get_db
from app.database.models import (
    Assessment,
    MoodEntry,
    TherapistConnection,
    TherapistMessage,
    TherapistProfile,
    User,
)
from app.schemas.therapists import (
    ConnectionConsentUpdate,
    ConnectionRequestCreate,
    ConnectionRespondRequest,
    PatientConnectionItem,
    TherapistMessageCreate,
    TherapistMessageResponse,
    TherapistOwnProfileResponse,
    TherapistProfileUpdate,
    TherapistPublicSummary,
)
from app.services import report_service
from app.services.audit_service import record_audit_log

router = APIRouter(prefix="/therapists", tags=["Therapists & Connections"])

THERAPIST_MESSAGING_DISCLAIMER = (
    "Direct messaging is for scheduled or asynchronous care coordination only. "
    "Therapists are not continuously available or monitoring emergencies. "
    "In an emergency, call Tele-MANAS (14416) or Emergency Services (112)."
)


def _ensure_therapist_profile(db: Session, user: User) -> TherapistProfile:
    profile = (
        db.query(TherapistProfile)
        .filter(TherapistProfile.user_id == user.id)
        .first()
    )
    if profile is None:
        profile = TherapistProfile(
            user_id=user.id,
            qualifications="",
            specializations=[],
            professional_description="",
            verification_status="pending_verification",
            share_contact_number=False,
            is_accepting_patients=True,
        )
        db.add(profile)
        db.commit()
        db.refresh(profile)
    return profile


def _format_public_phone(profile: TherapistProfile) -> str | None:
    if (
        profile.share_contact_number
        and profile.professional_phone_country_code
        and profile.professional_phone_number
    ):
        return f"{profile.professional_phone_country_code}{profile.professional_phone_number}"
    return None


def _build_public_summary(
    therapist_user: User,
    profile: TherapistProfile,
    connection: TherapistConnection | None = None,
) -> TherapistPublicSummary:
    return TherapistPublicSummary(
        therapist_id=therapist_user.id,
        full_name=therapist_user.full_name,
        qualifications=profile.qualifications,
        specializations=profile.specializations or [],
        professional_description=profile.professional_description,
        verification_status=profile.verification_status,
        availability=profile.availability,
        share_contact_number=profile.share_contact_number,
        professional_phone=_format_public_phone(profile),
        is_accepting_patients=profile.is_accepting_patients,
        connection_status=connection.status if connection else "none",
        connection_id=connection.id if connection else None,
    )


def _get_authorized_connection(
    db: Session,
    connection_id: int,
    user: User,
    *,
    require_accepted: bool = False,
) -> TherapistConnection:
    conn = (
        db.query(TherapistConnection)
        .filter(TherapistConnection.id == connection_id)
        .first()
    )
    if conn is None or user.id not in (conn.patient_id, conn.therapist_id):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Therapist connection not found.",
        )
    if require_accepted and conn.status != "accepted":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This feature is only available for accepted therapist connections.",
        )
    return conn


def _serialize_message(
    msg: TherapistMessage,
    sender_user: User,
) -> TherapistMessageResponse:
    return TherapistMessageResponse(
        id=msg.id,
        connection_id=msg.connection_id,
        sender_id=msg.sender_id,
        sender_role=sender_user.role,
        sender_name=sender_user.full_name,
        recipient_id=msg.recipient_id,
        content=msg.content,
        is_read=msg.is_read,
        read_at=msg.read_at,
        created_at=msg.created_at,
    )


# ---------------------------------------------------------------------------
# User-facing Therapist Directory, Connections, and Consent
# ---------------------------------------------------------------------------


@router.get("", response_model=List[TherapistPublicSummary])
def list_eligible_therapists(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    List registered therapists who are active and accepting patients.
    Contact numbers are included ONLY when share_contact_number is enabled.
    """
    rows = (
        db.query(User, TherapistProfile)
        .join(TherapistProfile, TherapistProfile.user_id == User.id)
        .filter(
            User.role == "therapist",
            User.is_active.is_(True),
            TherapistProfile.is_accepting_patients.is_(True),
        )
        .order_by(User.full_name.asc())
        .all()
    )

    user_connections = {}
    if current_user.role == "user":
        conns = (
            db.query(TherapistConnection)
            .filter(TherapistConnection.patient_id == current_user.id)
            .all()
        )
        user_connections = {c.therapist_id: c for c in conns}

    results: List[TherapistPublicSummary] = []
    for t_user, profile in rows:
        if not profile.qualifications.strip() and not profile.professional_description.strip():
            # Skip incomplete profiles with no published professional details
            continue
        results.append(
            _build_public_summary(
                t_user,
                profile,
                connection=user_connections.get(t_user.id),
            )
        )
    return results


@router.get("/connections/my", response_model=List[PatientConnectionItem])
def list_my_therapist_connections(
    current_user: User = Depends(get_current_patient_user),
    db: Session = Depends(get_db),
):
    conns = (
        db.query(TherapistConnection)
        .filter(TherapistConnection.patient_id == current_user.id)
        .order_by(TherapistConnection.updated_at.desc())
        .all()
    )
    items: List[PatientConnectionItem] = []
    for conn in conns:
        t_user = db.query(User).filter(User.id == conn.therapist_id).first()
        if not t_user:
            continue
        profile = _ensure_therapist_profile(db, t_user)
        unread = 0
        last_msg = None
        if conn.status == "accepted":
            unread = (
                db.query(TherapistMessage)
                .filter(
                    TherapistMessage.connection_id == conn.id,
                    TherapistMessage.recipient_id == current_user.id,
                    TherapistMessage.is_read.is_(False),
                )
                .count()
            )
            last_msg = (
                db.query(TherapistMessage)
                .filter(TherapistMessage.connection_id == conn.id)
                .order_by(TherapistMessage.created_at.desc())
                .first()
            )
        items.append(
            PatientConnectionItem(
                connection_id=conn.id,
                status=conn.status,
                request_note=conn.request_note,
                response_note=conn.response_note,
                requested_at=conn.requested_at,
                responded_at=conn.responded_at,
                share_assessments=conn.share_assessments,
                share_mood_summary=conn.share_mood_summary,
                share_full_report=conn.share_full_report,
                unread_count=unread,
                last_message_at=last_msg.created_at if last_msg else None,
                last_message_preview=(
                    last_msg.content[:90] + ("..." if len(last_msg.content) > 90 else "")
                    if last_msg
                    else None
                ),
                therapist=_build_public_summary(t_user, profile, connection=conn),
            )
        )
    return items


@router.post("/connections/request", response_model=PatientConnectionItem, status_code=status.HTTP_201_CREATED)
def request_therapist_connection(
    payload: ConnectionRequestCreate,
    current_user: User = Depends(get_current_patient_user),
    db: Session = Depends(get_db),
):
    if payload.therapist_id == current_user.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You cannot request a connection with yourself.",
        )

    therapist_user = (
        db.query(User)
        .filter(
            User.id == payload.therapist_id,
            User.role == "therapist",
            User.is_active.is_(True),
        )
        .first()
    )
    if therapist_user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Eligible therapist not found.",
        )

    profile = _ensure_therapist_profile(db, therapist_user)
    if not profile.is_accepting_patients:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This therapist is currently not accepting new patient requests.",
        )

    existing = (
        db.query(TherapistConnection)
        .filter(
            TherapistConnection.patient_id == current_user.id,
            TherapistConnection.therapist_id == therapist_user.id,
        )
        .first()
    )
    if existing:
        if existing.status == "pending":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="You already have a pending connection request with this therapist.",
            )
        if existing.status == "accepted":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="You are already connected with this therapist.",
            )
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A previous connection request to this therapist was declined.",
        )

    conn = TherapistConnection(
        patient_id=current_user.id,
        therapist_id=therapist_user.id,
        status="pending",
        request_note=payload.request_note,
        share_assessments=False,
        share_mood_summary=False,
        share_full_report=bool(payload.share_full_report),
    )
    db.add(conn)
    db.flush()

    record_audit_log(
        db,
        actor_user_id=current_user.id,
        target_user_id=therapist_user.id,
        action="therapist_connection_requested",
        resource_type="therapist_connection",
        resource_id=conn.id,
    )

    db.commit()
    db.refresh(conn)
    return PatientConnectionItem(
        connection_id=conn.id,
        status=conn.status,
        request_note=conn.request_note,
        response_note=conn.response_note,
        requested_at=conn.requested_at,
        responded_at=conn.responded_at,
        share_assessments=conn.share_assessments,
        share_mood_summary=conn.share_mood_summary,
        share_full_report=conn.share_full_report,
        unread_count=0,
        last_message_at=None,
        last_message_preview=None,
        therapist=_build_public_summary(therapist_user, profile, connection=conn),
    )


@router.put("/connections/{connection_id}/consent")
def update_connection_sharing_consent(
    connection_id: int,
    payload: ConnectionConsentUpdate,
    current_user: User = Depends(get_current_patient_user),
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
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Therapist connection not found.",
        )
    if conn.status != "accepted":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Sharing consent can only be configured for accepted connections.",
        )

    if payload.share_assessments is not None:
        conn.share_assessments = payload.share_assessments
    if payload.share_mood_summary is not None:
        conn.share_mood_summary = payload.share_mood_summary
    if payload.share_full_report is not None:
        conn.share_full_report = payload.share_full_report
    conn.consent_updated_at = datetime.now(timezone.utc)

    record_audit_log(
        db,
        actor_user_id=current_user.id,
        target_user_id=conn.therapist_id,
        action="patient_sharing_consent_updated",
        resource_type="therapist_connection",
        resource_id=conn.id,
        details={
            "share_assessments": conn.share_assessments,
            "share_mood_summary": conn.share_mood_summary,
            "share_full_report": conn.share_full_report,
        },
    )

    db.commit()
    db.refresh(conn)
    return {
        "connection_id": conn.id,
        "share_assessments": conn.share_assessments,
        "share_mood_summary": conn.share_mood_summary,
        "share_full_report": conn.share_full_report,
        "consent_updated_at": conn.consent_updated_at.isoformat() if conn.consent_updated_at else None,
    }


# ---------------------------------------------------------------------------
# Therapist Portal Endpoints (Strictly Therapist Role Only)
# ---------------------------------------------------------------------------


@router.get("/me/profile", response_model=TherapistOwnProfileResponse)
def get_my_therapist_profile(
    current_user: User = Depends(get_current_therapist_user),
    db: Session = Depends(get_db),
):
    profile = _ensure_therapist_profile(db, current_user)
    return TherapistOwnProfileResponse(
        therapist_id=current_user.id,
        full_name=current_user.full_name,
        email=current_user.email,
        qualifications=profile.qualifications,
        specializations=profile.specializations or [],
        professional_description=profile.professional_description,
        license_number=profile.license_number,
        verification_status=profile.verification_status,
        availability=profile.availability,
        professional_phone_country_code=profile.professional_phone_country_code,
        professional_phone_number=profile.professional_phone_number,
        share_contact_number=profile.share_contact_number,
        is_accepting_patients=profile.is_accepting_patients,
        updated_at=profile.updated_at,
    )


@router.put("/me/profile", response_model=TherapistOwnProfileResponse)
def update_my_therapist_profile(
    payload: TherapistProfileUpdate,
    current_user: User = Depends(get_current_therapist_user),
    db: Session = Depends(get_db),
):
    profile = _ensure_therapist_profile(db, current_user)
    previous_share = profile.share_contact_number

    if payload.full_name is not None:
        cleaned = payload.full_name.strip()
        if len(cleaned) < 2:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Full name must be at least 2 characters.",
            )
        current_user.full_name = cleaned

    profile.qualifications = payload.qualifications
    profile.specializations = payload.specializations
    profile.professional_description = payload.professional_description
    profile.license_number = payload.license_number
    profile.availability = payload.availability
    profile.professional_phone_country_code = payload.professional_phone_country_code
    profile.professional_phone_number = payload.professional_phone_number
    profile.share_contact_number = payload.share_contact_number
    profile.is_accepting_patients = payload.is_accepting_patients

    if previous_share != profile.share_contact_number:
        record_audit_log(
            db,
            actor_user_id=current_user.id,
            target_user_id=current_user.id,
            action="therapist_contact_visibility_updated",
            resource_type="therapist_profile",
            resource_id=profile.id,
            details={"share_contact_number": profile.share_contact_number},
        )

    db.commit()
    db.refresh(current_user)
    db.refresh(profile)

    return TherapistOwnProfileResponse(
        therapist_id=current_user.id,
        full_name=current_user.full_name,
        email=current_user.email,
        qualifications=profile.qualifications,
        specializations=profile.specializations or [],
        professional_description=profile.professional_description,
        license_number=profile.license_number,
        verification_status=profile.verification_status,
        availability=profile.availability,
        professional_phone_country_code=profile.professional_phone_country_code,
        professional_phone_number=profile.professional_phone_number,
        share_contact_number=profile.share_contact_number,
        is_accepting_patients=profile.is_accepting_patients,
        updated_at=profile.updated_at,
    )


@router.get("/me/dashboard")
def get_therapist_dashboard(
    current_user: User = Depends(get_current_therapist_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    profile = _ensure_therapist_profile(db, current_user)

    accepted_conns = (
        db.query(TherapistConnection)
        .filter(
            TherapistConnection.therapist_id == current_user.id,
            TherapistConnection.status == "accepted",
        )
        .all()
    )
    pending_conns = (
        db.query(TherapistConnection)
        .filter(
            TherapistConnection.therapist_id == current_user.id,
            TherapistConnection.status == "pending",
        )
        .order_by(TherapistConnection.requested_at.desc())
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

    shared_reports_count = sum(
        1
        for c in accepted_conns
        if c.share_assessments or c.share_mood_summary or c.share_full_report
    )

    pending_requests = []
    for conn in pending_conns:
        patient = db.query(User).filter(User.id == conn.patient_id).first()
        if not patient:
            continue
        pending_requests.append(
            {
                "connection_id": conn.id,
                "patient_id": patient.id,
                "patient_name": patient.full_name,
                "request_note": conn.request_note,
                "requested_at": conn.requested_at.isoformat(),
            }
        )

    return {
        "therapist": {
            "id": current_user.id,
            "full_name": current_user.full_name,
            "email": current_user.email,
            "verification_status": profile.verification_status,
            "profile_complete": bool(
                profile.qualifications.strip() and profile.professional_description.strip()
            ),
        },
        "overview": {
            "connected_patients_count": len(accepted_conns),
            "pending_requests_count": len(pending_requests),
            "unread_messages_count": unread_messages_count,
            "shared_reports_count": shared_reports_count,
            "appointments_supported": False,
            "appointments_notice": (
                "Appointment scheduling is not configured in this deployment. "
                "Use direct messaging to coordinate sessions."
            ),
        },
        "pending_requests": pending_requests,
    }


@router.post("/connections/{connection_id}/respond")
def respond_to_connection_request(
    connection_id: int,
    payload: ConnectionRespondRequest,
    current_user: User = Depends(get_current_therapist_user),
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
            detail=f"This connection request has already been {conn.status}.",
        )

    conn.status = "accepted" if payload.action == "accept" else "rejected"
    conn.response_note = payload.response_note
    conn.responded_at = datetime.now(timezone.utc)

    record_audit_log(
        db,
        actor_user_id=current_user.id,
        target_user_id=conn.patient_id,
        action=f"therapist_connection_{conn.status}",
        resource_type="therapist_connection",
        resource_id=conn.id,
    )

    db.commit()
    db.refresh(conn)
    if conn.status == "accepted":
        report_service.get_or_generate_latest_report(
            db,
            conn.patient_id,
            trigger_source="therapist_connection",
        )
    return {
        "connection_id": conn.id,
        "status": conn.status,
        "response_note": conn.response_note,
        "responded_at": conn.responded_at.isoformat() if conn.responded_at else None,
    }


@router.get("/me/patients")
def list_therapist_patients(
    current_user: User = Depends(get_current_therapist_user),
    db: Session = Depends(get_db),
) -> List[Dict[str, Any]]:
    conns = (
        db.query(TherapistConnection)
        .filter(
            TherapistConnection.therapist_id == current_user.id,
            TherapistConnection.status == "accepted",
        )
        .order_by(TherapistConnection.updated_at.desc())
        .all()
    )
    patients: List[Dict[str, Any]] = []
    for conn in conns:
        patient = db.query(User).filter(User.id == conn.patient_id).first()
        if not patient:
            continue
        unread = (
            db.query(TherapistMessage)
            .filter(
                TherapistMessage.connection_id == conn.id,
                TherapistMessage.recipient_id == current_user.id,
                TherapistMessage.is_read.is_(False),
            )
            .count()
        )
        last_msg = (
            db.query(TherapistMessage)
            .filter(TherapistMessage.connection_id == conn.id)
            .order_by(TherapistMessage.created_at.desc())
            .first()
        )
        patients.append(
            {
                "connection_id": conn.id,
                "patient_id": patient.id,
                "patient_name": patient.full_name,
                "status": conn.status,
                "connected_at": conn.responded_at.isoformat() if conn.responded_at else conn.requested_at.isoformat(),
                "last_message_at": last_msg.created_at.isoformat() if last_msg else None,
                "last_message_preview": (
                    last_msg.content[:90] + ("..." if len(last_msg.content) > 90 else "")
                    if last_msg
                    else None
                ),
                "unread_count": unread,
                "share_assessments": conn.share_assessments,
                "share_mood_summary": conn.share_mood_summary,
                "share_full_report": conn.share_full_report,
                "has_shared_reports": bool(
                    conn.share_assessments or conn.share_mood_summary or conn.share_full_report
                ),
            }
        )
    return patients


@router.get("/me/patients/{connection_id}")
def get_connected_patient_details(
    connection_id: int,
    current_user: User = Depends(get_current_therapist_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """
    Return ONLY explicitly authorized patient details for an accepted connection.
    Never exposes emergency contacts, private AI chatbot conversations, or memories.
    """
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
            detail="Connected patient not found.",
        )
    if conn.status != "accepted":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Patient details are accessible only after the connection is accepted.",
        )

    patient = db.query(User).filter(User.id == conn.patient_id).first()
    if patient is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Patient account not found.")

    shared_assessments = None
    if conn.share_assessments:
        assessments = (
            db.query(Assessment)
            .filter(
                Assessment.user_id == patient.id,
                Assessment.status == "completed",
            )
            .order_by(Assessment.completed_at.desc())
            .limit(10)
            .all()
        )
        shared_assessments = [
            {
                "id": a.id,
                "assessment_type": a.assessment_type,
                "total_score": a.total_score,
                "severity_level": a.severity_level,
                "item9_flagged": a.item9_flagged,
                "completed_at": a.completed_at.isoformat() if a.completed_at else None,
            }
            for a in assessments
        ]
        record_audit_log(
            db,
            actor_user_id=current_user.id,
            target_user_id=patient.id,
            action="therapist_viewed_shared_assessments",
            resource_type="therapist_connection",
            resource_id=conn.id,
        )

    shared_moods = None
    if conn.share_mood_summary:
        moods = (
            db.query(MoodEntry)
            .filter(MoodEntry.user_id == patient.id)
            .order_by(MoodEntry.recorded_at.desc())
            .limit(7)
            .all()
        )
        shared_moods = {
            "recent_count": len(moods),
            "average_score": (
                round(sum(m.mood_score for m in moods) / len(moods), 1) if moods else None
            ),
            "entries": [
                {
                    "id": m.id,
                    "mood_label": m.mood_label,
                    "mood_score": m.mood_score,
                    "energy_level": m.energy_level,
                    "recorded_at": m.recorded_at.isoformat(),
                }
                for m in moods
            ],
        }
        record_audit_log(
            db,
            actor_user_id=current_user.id,
            target_user_id=patient.id,
            action="therapist_viewed_shared_moods",
            resource_type="therapist_connection",
            resource_id=conn.id,
        )

    if conn.share_assessments or conn.share_mood_summary:
        db.commit()

    return {
        "connection_id": conn.id,
        "patient": {
            "id": patient.id,
            "full_name": patient.full_name,
            "connected_at": conn.responded_at.isoformat() if conn.responded_at else conn.requested_at.isoformat(),
            "request_note": conn.request_note,
        },
        "consent": {
            "share_assessments": conn.share_assessments,
            "share_mood_summary": conn.share_mood_summary,
            "consent_updated_at": conn.consent_updated_at.isoformat() if conn.consent_updated_at else None,
        },
        "shared_assessments": shared_assessments,
        "shared_mood_summary": shared_moods,
        "privacy_notice": (
            "Only records explicitly authorized by the patient are visible here. "
            "Private AI support chats, conversation memories, and emergency contacts remain private."
        ),
    }


# ---------------------------------------------------------------------------
# Secure 1-on-1 User-Therapist Messaging (Accepted Connections Only)
# ---------------------------------------------------------------------------


@router.get("/messages/unread-count")
def get_unread_therapist_messages_count(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    count = (
        db.query(TherapistMessage)
        .filter(
            TherapistMessage.recipient_id == current_user.id,
            TherapistMessage.is_read.is_(False),
        )
        .count()
    )
    return {"unread_count": count}


@router.get("/connections/{connection_id}/messages")
def get_connection_messages(
    connection_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    conn = _get_authorized_connection(db, connection_id, current_user, require_accepted=True)

    # Mark incoming unread messages as read for the viewing participant
    unread_incoming = (
        db.query(TherapistMessage)
        .filter(
            TherapistMessage.connection_id == conn.id,
            TherapistMessage.recipient_id == current_user.id,
            TherapistMessage.is_read.is_(False),
        )
        .all()
    )
    if unread_incoming:
        now = datetime.now(timezone.utc)
        for msg in unread_incoming:
            msg.is_read = True
            msg.read_at = now
        db.commit()

    messages = (
        db.query(TherapistMessage)
        .filter(TherapistMessage.connection_id == conn.id)
        .order_by(TherapistMessage.created_at.asc())
        .all()
    )
    patient = db.query(User).filter(User.id == conn.patient_id).first()
    therapist = db.query(User).filter(User.id == conn.therapist_id).first()
    user_map = {}
    if patient:
        user_map[patient.id] = patient
    if therapist:
        user_map[therapist.id] = therapist

    other_user = therapist if current_user.id == conn.patient_id else patient

    return {
        "connection_id": conn.id,
        "other_participant": {
            "id": other_user.id if other_user else None,
            "full_name": other_user.full_name if other_user else "Participant",
            "role": other_user.role if other_user else "user",
        },
        "disclaimer": THERAPIST_MESSAGING_DISCLAIMER,
        "messages": [
            _serialize_message(m, user_map[m.sender_id]).model_dump()
            for m in messages
            if m.sender_id in user_map
        ],
    }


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
    conn = _get_authorized_connection(db, connection_id, current_user, require_accepted=True)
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
    return _serialize_message(msg, current_user)
