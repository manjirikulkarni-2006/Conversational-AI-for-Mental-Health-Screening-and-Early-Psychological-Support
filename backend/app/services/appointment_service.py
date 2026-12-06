import secrets
from datetime import date, datetime, timedelta, timezone
from typing import Dict, List, Optional, Tuple

from fastapi import HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database.models import (
    Appointment,
    AppointmentSlot,
    TherapistConnection,
    TherapistProfile,
    User,
)
from app.schemas.appointments import (
    AppointmentBookRequest,
    AppointmentListResponse,
    AppointmentResponse,
    AppointmentSlotBatchCreate,
    AppointmentSlotCreate,
    AppointmentSlotResponse,
    AppointmentSlotUpdate,
    AppointmentTherapistSummary,
    AvailableDateSummary,
    TherapistAvailabilityResponse,
)
from app.services.audit_service import record_audit_log

IST = timezone(timedelta(hours=5, minutes=30))


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def now_ist() -> datetime:
    return datetime.now(IST)


def _to_minutes(hhmm: str) -> int:
    hours, minutes = map(int, hhmm.split(":"))
    return hours * 60 + minutes


def _minutes_to_hhmm(total_minutes: int) -> str:
    hours, minutes = divmod(total_minutes, 60)
    return f"{hours:02d}:{minutes:02d}"


def slot_start_ist(slot_date: date, start_time: str) -> datetime:
    hour, minute = map(int, start_time.split(":"))
    return datetime(slot_date.year, slot_date.month, slot_date.day, hour, minute, tzinfo=IST)


def is_slot_in_past(slot_date: date, start_time: str) -> bool:
    return slot_start_ist(slot_date, start_time) <= now_ist()


def slots_overlap(start_a: str, end_a: str, start_b: str, end_b: str) -> bool:
    return _to_minutes(start_a) < _to_minutes(end_b) and _to_minutes(end_a) > _to_minutes(start_b)


def _generate_booking_reference(slot_date: date) -> str:
    token = secrets.token_hex(3).upper()
    return f"MC-{slot_date.strftime('%Y%m%d')}-{token}"


def _format_public_phone(profile: Optional[TherapistProfile]) -> Optional[str]:
    if (
        profile
        and profile.share_contact_number
        and profile.professional_phone_country_code
        and profile.professional_phone_number
    ):
        return f"{profile.professional_phone_country_code}{profile.professional_phone_number}"
    return None


def _ensure_therapist_profile(db: Session, user: User) -> TherapistProfile:
    profile = db.query(TherapistProfile).filter(TherapistProfile.user_id == user.id).first()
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


def _get_active_therapist_and_profile(
    db: Session,
    therapist_id: int,
    *,
    require_accepting: bool = True,
) -> Tuple[User, TherapistProfile]:
    therapist = (
        db.query(User)
        .filter(
            User.id == therapist_id,
            User.role == "therapist",
            User.is_active.is_(True),
        )
        .first()
    )
    if therapist is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Therapist not found.",
        )
    profile = _ensure_therapist_profile(db, therapist)
    if require_accepting and not profile.is_accepting_patients:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This therapist is currently not accepting new appointments.",
        )
    return therapist, profile


def _serialize_slot(
    slot: AppointmentSlot,
    *,
    booked_appt: Optional[Appointment] = None,
    patient_name: Optional[str] = None,
) -> AppointmentSlotResponse:
    return AppointmentSlotResponse(
        id=slot.id,
        therapist_id=slot.therapist_id,
        slot_date=slot.slot_date,
        start_time=slot.start_time,
        end_time=slot.end_time,
        session_mode=slot.session_mode,
        notes=slot.notes,
        status=slot.status,
        is_past=is_slot_in_past(slot.slot_date, slot.start_time),
        booked_patient_name=patient_name,
        booked_appointment_id=booked_appt.id if booked_appt else None,
        booked_reference=booked_appt.booking_reference if booked_appt else None,
        created_at=slot.created_at,
        updated_at=slot.updated_at,
    )


def _serialize_appointment(
    appt: Appointment,
    patient: User,
    therapist: User,
    profile: Optional[TherapistProfile],
) -> AppointmentResponse:
    upcoming = appt.status == "booked" and not is_slot_in_past(
        appt.appointment_date, appt.start_time
    )
    return AppointmentResponse(
        id=appt.id,
        booking_reference=appt.booking_reference,
        patient_id=appt.patient_id,
        patient_name=patient.full_name,
        therapist_id=appt.therapist_id,
        therapist_name=therapist.full_name,
        therapist_qualifications=profile.qualifications if profile else "",
        therapist_specializations=(profile.specializations or []) if profile else [],
        slot_id=appt.slot_id,
        appointment_date=appt.appointment_date,
        start_time=appt.start_time,
        end_time=appt.end_time,
        session_mode=appt.session_mode,
        status=appt.status,
        is_upcoming=upcoming,
        reason=appt.reason,
        cancellation_reason=appt.cancellation_reason,
        cancelled_by_role=appt.cancelled_by_role,
        cancelled_at=appt.cancelled_at,
        completed_at=appt.completed_at,
        booked_at=appt.booked_at,
        updated_at=appt.updated_at,
    )


def _build_therapist_summary(
    db: Session,
    t_user: User,
    profile: TherapistProfile,
    *,
    connection_status: str = "none",
) -> AppointmentTherapistSummary:
    today_ist = now_ist().date()
    candidate_slots = (
        db.query(AppointmentSlot)
        .filter(
            AppointmentSlot.therapist_id == t_user.id,
            AppointmentSlot.status == "available",
            AppointmentSlot.slot_date >= today_ist,
        )
        .order_by(AppointmentSlot.slot_date.asc(), AppointmentSlot.start_time.asc())
        .all()
    )
    upcoming_slots = [s for s in candidate_slots if not is_slot_in_past(s.slot_date, s.start_time)]
    return AppointmentTherapistSummary(
        therapist_id=t_user.id,
        full_name=t_user.full_name,
        qualifications=profile.qualifications,
        specializations=profile.specializations or [],
        professional_description=profile.professional_description,
        verification_status=profile.verification_status,
        availability=profile.availability,
        share_contact_number=profile.share_contact_number,
        professional_phone=_format_public_phone(profile),
        is_accepting_patients=profile.is_accepting_patients,
        connection_status=connection_status,
        upcoming_available_slots_count=len(upcoming_slots),
        next_available_date=upcoming_slots[0].slot_date if upcoming_slots else None,
    )


def list_therapists_for_booking(
    db: Session,
    current_user: User,
    *,
    search: Optional[str] = None,
    specialization: Optional[str] = None,
) -> List[AppointmentTherapistSummary]:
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

    conn_map: Dict[int, str] = {}
    if current_user.role == "user":
        conns = (
            db.query(TherapistConnection)
            .filter(TherapistConnection.patient_id == current_user.id)
            .all()
        )
        conn_map = {c.therapist_id: c.status for c in conns}

    q_clean = search.strip().lower() if search and search.strip() else None
    spec_clean = (
        specialization.strip().lower() if specialization and specialization.strip() else None
    )

    results: List[AppointmentTherapistSummary] = []
    for t_user, profile in rows:
        summary = _build_therapist_summary(
            db,
            t_user,
            profile,
            connection_status=conn_map.get(t_user.id, "none"),
        )
        has_details = bool(
            profile.qualifications.strip()
            or profile.professional_description.strip()
            or (profile.specializations and len(profile.specializations) > 0)
        )
        if not has_details and summary.upcoming_available_slots_count == 0:
            continue

        if q_clean:
            haystack = " ".join(
                [
                    t_user.full_name,
                    profile.qualifications or "",
                    profile.professional_description or "",
                    " ".join(profile.specializations or []),
                ]
            ).lower()
            if q_clean not in haystack:
                continue

        if spec_clean:
            specs = [s.lower() for s in (profile.specializations or [])]
            if not any(spec_clean in s for s in specs):
                continue

        results.append(summary)
    return results


def get_therapist_availability(
    db: Session,
    current_user: User,
    therapist_id: int,
    *,
    selected_date: Optional[date] = None,
) -> TherapistAvailabilityResponse:
    t_user, profile = _get_active_therapist_and_profile(
        db, therapist_id, require_accepting=True
    )
    conn_status = "none"
    if current_user.role == "user":
        conn = (
            db.query(TherapistConnection)
            .filter(
                TherapistConnection.patient_id == current_user.id,
                TherapistConnection.therapist_id == t_user.id,
            )
            .first()
        )
        if conn:
            conn_status = conn.status

    summary = _build_therapist_summary(db, t_user, profile, connection_status=conn_status)

    today_ist = now_ist().date()
    all_available = (
        db.query(AppointmentSlot)
        .filter(
            AppointmentSlot.therapist_id == t_user.id,
            AppointmentSlot.status == "available",
            AppointmentSlot.slot_date >= today_ist,
        )
        .order_by(AppointmentSlot.slot_date.asc(), AppointmentSlot.start_time.asc())
        .all()
    )
    upcoming_available = [
        s for s in all_available if not is_slot_in_past(s.slot_date, s.start_time)
    ]

    date_counts: Dict[date, int] = {}
    for slot in upcoming_available:
        date_counts[slot.slot_date] = date_counts.get(slot.slot_date, 0) + 1

    available_dates = [
        AvailableDateSummary(slot_date=d, available_count=count)
        for d, count in sorted(date_counts.items())
    ]

    filtered_slots = (
        [s for s in upcoming_available if s.slot_date == selected_date]
        if selected_date is not None
        else upcoming_available
    )

    return TherapistAvailabilityResponse(
        therapist=summary,
        available_dates=available_dates,
        slots=[_serialize_slot(s) for s in filtered_slots],
    )


def _check_patient_time_conflict(
    db: Session,
    patient_id: int,
    target_date: date,
    start_time: str,
    end_time: str,
    *,
    exclude_appointment_id: Optional[int] = None,
) -> None:
    existing_appointments = (
        db.query(Appointment)
        .filter(
            Appointment.patient_id == patient_id,
            Appointment.appointment_date == target_date,
            Appointment.status == "booked",
        )
        .all()
    )
    for appt in existing_appointments:
        if exclude_appointment_id is not None and appt.id == exclude_appointment_id:
            continue
        if slots_overlap(appt.start_time, appt.end_time, start_time, end_time):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    f"You already have another booked appointment on {target_date.isoformat()} "
                    f"from {appt.start_time} to {appt.end_time}."
                ),
            )


def book_appointment(
    db: Session,
    patient: User,
    payload: AppointmentBookRequest,
) -> AppointmentResponse:
    slot = db.query(AppointmentSlot).filter(AppointmentSlot.id == payload.slot_id).first()
    if slot is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Appointment slot not found.",
        )

    therapist, profile = _get_active_therapist_and_profile(
        db, slot.therapist_id, require_accepting=True
    )

    if is_slot_in_past(slot.slot_date, slot.start_time):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot book an appointment slot in the past.",
        )

    if slot.status != "available":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This time slot is no longer available.",
        )

    _check_patient_time_conflict(
        db, patient.id, slot.slot_date, slot.start_time, slot.end_time
    )

    # Atomic conditional update prevents race-condition double booking
    claimed = (
        db.query(AppointmentSlot)
        .filter(
            AppointmentSlot.id == slot.id,
            AppointmentSlot.status == "available",
        )
        .update({"status": "booked", "updated_at": utcnow()}, synchronize_session=False)
    )
    if claimed != 1:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This time slot was just booked by another user. Please choose another slot.",
        )

    appt = Appointment(
        booking_reference=_generate_booking_reference(slot.slot_date),
        patient_id=patient.id,
        therapist_id=therapist.id,
        slot_id=slot.id,
        appointment_date=slot.slot_date,
        start_time=slot.start_time,
        end_time=slot.end_time,
        session_mode=slot.session_mode,
        status="booked",
        reason=payload.reason,
    )
    db.add(appt)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This time slot is already booked.",
        ) from exc

    record_audit_log(
        db,
        actor_user_id=patient.id,
        target_user_id=therapist.id,
        action="appointment_booked",
        resource_type="appointment",
        resource_id=appt.id,
        details={
            "slot_id": slot.id,
            "appointment_date": slot.slot_date.isoformat(),
            "start_time": slot.start_time,
            "booking_reference": appt.booking_reference,
        },
    )

    db.commit()
    db.refresh(appt)
    return _serialize_appointment(appt, patient, therapist, profile)


def list_patient_appointments(db: Session, patient: User) -> AppointmentListResponse:
    rows = (
        db.query(Appointment)
        .filter(Appointment.patient_id == patient.id)
        .order_by(Appointment.appointment_date.asc(), Appointment.start_time.asc())
        .all()
    )
    therapist_ids = {a.therapist_id for a in rows}
    therapists = (
        {u.id: u for u in db.query(User).filter(User.id.in_(therapist_ids)).all()}
        if therapist_ids
        else {}
    )
    profiles = (
        {
            p.user_id: p
            for p in db.query(TherapistProfile)
            .filter(TherapistProfile.user_id.in_(therapist_ids))
            .all()
        }
        if therapist_ids
        else {}
    )

    upcoming: List[AppointmentResponse] = []
    previous: List[AppointmentResponse] = []
    for appt in rows:
        t_user = therapists.get(appt.therapist_id)
        if not t_user:
            continue
        item = _serialize_appointment(appt, patient, t_user, profiles.get(t_user.id))
        if item.is_upcoming:
            upcoming.append(item)
        else:
            previous.append(item)

    previous.sort(
        key=lambda a: (a.appointment_date, a.start_time, a.booked_at),
        reverse=True,
    )

    return AppointmentListResponse(
        upcoming=upcoming,
        previous=previous,
        counts={
            "upcoming": len(upcoming),
            "previous": len(previous),
            "total": len(upcoming) + len(previous),
        },
    )


def cancel_patient_appointment(
    db: Session,
    patient: User,
    appointment_id: int,
    cancellation_reason: Optional[str] = None,
) -> AppointmentResponse:
    appt = (
        db.query(Appointment)
        .filter(Appointment.id == appointment_id, Appointment.patient_id == patient.id)
        .first()
    )
    if appt is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Appointment not found.",
        )
    if appt.status != "booked":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot cancel an appointment that is already {appt.status}.",
        )
    if is_slot_in_past(appt.appointment_date, appt.start_time):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Past appointments cannot be cancelled.",
        )

    now = utcnow()
    appt.status = "cancelled"
    appt.cancellation_reason = cancellation_reason
    appt.cancelled_by_role = "user"
    appt.cancelled_at = now

    if appt.slot_id is not None:
        db.query(AppointmentSlot).filter(
            AppointmentSlot.id == appt.slot_id,
            AppointmentSlot.status == "booked",
        ).update({"status": "available", "updated_at": now}, synchronize_session=False)

    record_audit_log(
        db,
        actor_user_id=patient.id,
        target_user_id=appt.therapist_id,
        action="appointment_cancelled_by_user",
        resource_type="appointment",
        resource_id=appt.id,
        details={"booking_reference": appt.booking_reference},
    )

    db.commit()
    db.refresh(appt)
    t_user = db.query(User).filter(User.id == appt.therapist_id).first()
    profile = (
        db.query(TherapistProfile)
        .filter(TherapistProfile.user_id == appt.therapist_id)
        .first()
    )
    return _serialize_appointment(appt, patient, t_user, profile)


def reschedule_patient_appointment(
    db: Session,
    patient: User,
    appointment_id: int,
    new_slot_id: int,
    reason: Optional[str] = None,
) -> AppointmentResponse:
    appt = (
        db.query(Appointment)
        .filter(Appointment.id == appointment_id, Appointment.patient_id == patient.id)
        .first()
    )
    if appt is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Appointment not found.",
        )
    if appt.status != "booked":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot reschedule an appointment that is already {appt.status}.",
        )
    if is_slot_in_past(appt.appointment_date, appt.start_time):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Past appointments cannot be rescheduled.",
        )
    if appt.slot_id == new_slot_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Please choose a different time slot to reschedule.",
        )

    new_slot = db.query(AppointmentSlot).filter(AppointmentSlot.id == new_slot_id).first()
    if new_slot is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Selected replacement time slot not found.",
        )

    therapist, profile = _get_active_therapist_and_profile(
        db, new_slot.therapist_id, require_accepting=True
    )

    if is_slot_in_past(new_slot.slot_date, new_slot.start_time):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot reschedule to a time slot in the past.",
        )
    if new_slot.status != "available":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="The selected replacement slot is no longer available.",
        )

    _check_patient_time_conflict(
        db,
        patient.id,
        new_slot.slot_date,
        new_slot.start_time,
        new_slot.end_time,
        exclude_appointment_id=appt.id,
    )

    now = utcnow()
    claimed = (
        db.query(AppointmentSlot)
        .filter(
            AppointmentSlot.id == new_slot.id,
            AppointmentSlot.status == "available",
        )
        .update({"status": "booked", "updated_at": now}, synchronize_session=False)
    )
    if claimed != 1:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="The selected replacement slot was just booked by another user.",
        )

    old_slot_id = appt.slot_id
    if old_slot_id is not None:
        db.query(AppointmentSlot).filter(
            AppointmentSlot.id == old_slot_id,
            AppointmentSlot.status == "booked",
        ).update({"status": "available", "updated_at": now}, synchronize_session=False)

    appt.slot_id = new_slot.id
    appt.therapist_id = therapist.id
    appt.appointment_date = new_slot.slot_date
    appt.start_time = new_slot.start_time
    appt.end_time = new_slot.end_time
    appt.session_mode = new_slot.session_mode
    if reason is not None:
        appt.reason = reason

    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="The selected replacement slot is already booked.",
        ) from exc

    record_audit_log(
        db,
        actor_user_id=patient.id,
        target_user_id=therapist.id,
        action="appointment_rescheduled",
        resource_type="appointment",
        resource_id=appt.id,
        details={
            "old_slot_id": old_slot_id,
            "new_slot_id": new_slot.id,
            "appointment_date": new_slot.slot_date.isoformat(),
            "start_time": new_slot.start_time,
        },
    )

    db.commit()
    db.refresh(appt)
    return _serialize_appointment(appt, patient, therapist, profile)


# ---------------------------------------------------------------------------
# Therapist Slot & Appointment Management
# ---------------------------------------------------------------------------


def list_therapist_slots(
    db: Session,
    therapist: User,
    *,
    slot_date: Optional[date] = None,
    slot_status: Optional[str] = None,
) -> List[AppointmentSlotResponse]:
    query = db.query(AppointmentSlot).filter(AppointmentSlot.therapist_id == therapist.id)
    if slot_date is not None:
        query = query.filter(AppointmentSlot.slot_date == slot_date)
    if slot_status:
        query = query.filter(AppointmentSlot.status == slot_status)

    slots = query.order_by(
        AppointmentSlot.slot_date.asc(), AppointmentSlot.start_time.asc()
    ).all()

    slot_ids = [s.id for s in slots if s.status == "booked"]
    booked_map: Dict[int, Tuple[Appointment, Optional[User]]] = {}
    if slot_ids:
        appts = (
            db.query(Appointment)
            .filter(Appointment.slot_id.in_(slot_ids), Appointment.status == "booked")
            .all()
        )
        patient_ids = {a.patient_id for a in appts}
        patients = (
            {u.id: u for u in db.query(User).filter(User.id.in_(patient_ids)).all()}
            if patient_ids
            else {}
        )
        for a in appts:
            if a.slot_id is not None:
                booked_map[a.slot_id] = (a, patients.get(a.patient_id))

    result: List[AppointmentSlotResponse] = []
    for slot in slots:
        appt, patient = booked_map.get(slot.id, (None, None))
        result.append(
            _serialize_slot(
                slot,
                booked_appt=appt,
                patient_name=patient.full_name if patient else None,
            )
        )
    return result


def create_therapist_slot(
    db: Session,
    therapist: User,
    payload: AppointmentSlotCreate,
) -> AppointmentSlotResponse:
    _ensure_therapist_profile(db, therapist)

    if is_slot_in_past(payload.slot_date, payload.start_time):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot create an appointment slot in the past.",
        )

    existing_same_day = (
        db.query(AppointmentSlot)
        .filter(
            AppointmentSlot.therapist_id == therapist.id,
            AppointmentSlot.slot_date == payload.slot_date,
        )
        .all()
    )
    for existing in existing_same_day:
        if slots_overlap(
            existing.start_time, existing.end_time, payload.start_time, payload.end_time
        ):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    f"Overlaps with an existing slot on {payload.slot_date.isoformat()} "
                    f"({existing.start_time} - {existing.end_time})."
                ),
            )

    slot = AppointmentSlot(
        therapist_id=therapist.id,
        slot_date=payload.slot_date,
        start_time=payload.start_time,
        end_time=payload.end_time,
        session_mode=payload.session_mode,
        notes=payload.notes,
        status="available",
    )
    db.add(slot)
    db.commit()
    db.refresh(slot)
    return _serialize_slot(slot)


def create_therapist_slots_batch(
    db: Session,
    therapist: User,
    payload: AppointmentSlotBatchCreate,
) -> dict:
    _ensure_therapist_profile(db, therapist)

    start_mins = _to_minutes(payload.start_time)
    end_mins = _to_minutes(payload.end_time)
    step = payload.slot_duration_minutes + payload.break_minutes

    created_slots: List[AppointmentSlot] = []
    skipped_count = 0

    current_date = payload.start_date
    while current_date <= payload.end_date:
        if payload.weekdays_only and current_date.weekday() >= 5:
            current_date += timedelta(days=1)
            continue

        existing_day = (
            db.query(AppointmentSlot)
            .filter(
                AppointmentSlot.therapist_id == therapist.id,
                AppointmentSlot.slot_date == current_date,
            )
            .all()
        )
        occupied_ranges = [(s.start_time, s.end_time) for s in existing_day]

        cursor = start_mins
        while cursor + payload.slot_duration_minutes <= end_mins:
            s_time = _minutes_to_hhmm(cursor)
            e_time = _minutes_to_hhmm(cursor + payload.slot_duration_minutes)

            if is_slot_in_past(current_date, s_time):
                skipped_count += 1
            elif any(slots_overlap(os, oe, s_time, e_time) for os, oe in occupied_ranges):
                skipped_count += 1
            else:
                slot = AppointmentSlot(
                    therapist_id=therapist.id,
                    slot_date=current_date,
                    start_time=s_time,
                    end_time=e_time,
                    session_mode=payload.session_mode,
                    notes=payload.notes,
                    status="available",
                )
                db.add(slot)
                created_slots.append(slot)
                occupied_ranges.append((s_time, e_time))

            cursor += step

        current_date += timedelta(days=1)

    if created_slots:
        db.commit()
        for slot in created_slots:
            db.refresh(slot)

    return {
        "created_count": len(created_slots),
        "skipped_count": skipped_count,
        "slots": [_serialize_slot(s) for s in created_slots],
    }


def update_therapist_slot(
    db: Session,
    therapist: User,
    slot_id: int,
    payload: AppointmentSlotUpdate,
) -> AppointmentSlotResponse:
    slot = (
        db.query(AppointmentSlot)
        .filter(
            AppointmentSlot.id == slot_id,
            AppointmentSlot.therapist_id == therapist.id,
        )
        .first()
    )
    if slot is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Appointment slot not found.",
        )

    if slot.status == "booked" and payload.status is not None and payload.status != "booked":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cannot change availability of a booked slot directly. Cancel the appointment first.",
        )

    if payload.status is not None:
        slot.status = payload.status
    if payload.session_mode is not None:
        slot.session_mode = payload.session_mode
    if payload.notes is not None:
        slot.notes = payload.notes

    db.commit()
    db.refresh(slot)
    return _serialize_slot(slot)


def delete_therapist_slot(db: Session, therapist: User, slot_id: int) -> dict:
    slot = (
        db.query(AppointmentSlot)
        .filter(
            AppointmentSlot.id == slot_id,
            AppointmentSlot.therapist_id == therapist.id,
        )
        .first()
    )
    if slot is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Appointment slot not found.",
        )
    if slot.status == "booked":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cannot delete a booked slot. Cancel the linked appointment first.",
        )

    db.delete(slot)
    db.commit()
    return {"deleted": True, "slot_id": slot_id}


def list_therapist_appointments(db: Session, therapist: User) -> AppointmentListResponse:
    rows = (
        db.query(Appointment)
        .filter(Appointment.therapist_id == therapist.id)
        .order_by(Appointment.appointment_date.asc(), Appointment.start_time.asc())
        .all()
    )
    patient_ids = {a.patient_id for a in rows}
    patients = (
        {u.id: u for u in db.query(User).filter(User.id.in_(patient_ids)).all()}
        if patient_ids
        else {}
    )
    profile = db.query(TherapistProfile).filter(TherapistProfile.user_id == therapist.id).first()

    upcoming: List[AppointmentResponse] = []
    previous: List[AppointmentResponse] = []
    for appt in rows:
        patient = patients.get(appt.patient_id)
        if not patient:
            continue
        item = _serialize_appointment(appt, patient, therapist, profile)
        if item.is_upcoming:
            upcoming.append(item)
        else:
            previous.append(item)

    previous.sort(
        key=lambda a: (a.appointment_date, a.start_time, a.booked_at),
        reverse=True,
    )

    return AppointmentListResponse(
        upcoming=upcoming,
        previous=previous,
        counts={
            "upcoming": len(upcoming),
            "previous": len(previous),
            "total": len(upcoming) + len(previous),
        },
    )


def update_therapist_appointment_status(
    db: Session,
    therapist: User,
    appointment_id: int,
    *,
    action: str,
    reason: Optional[str] = None,
    block_slot: bool = False,
) -> AppointmentResponse:
    appt = (
        db.query(Appointment)
        .filter(
            Appointment.id == appointment_id,
            Appointment.therapist_id == therapist.id,
        )
        .first()
    )
    if appt is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Appointment not found.",
        )
    if appt.status != "booked":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot update an appointment that is already {appt.status}.",
        )

    now = utcnow()
    if action == "complete":
        appt.status = "completed"
        appt.completed_at = now
        audit_action = "appointment_completed_by_therapist"
    else:
        appt.status = "cancelled"
        appt.cancelled_by_role = "therapist"
        appt.cancelled_at = now
        appt.cancellation_reason = reason
        audit_action = "appointment_cancelled_by_therapist"
        if appt.slot_id is not None:
            new_slot_status = "blocked" if block_slot else "available"
            db.query(AppointmentSlot).filter(
                AppointmentSlot.id == appt.slot_id,
                AppointmentSlot.status == "booked",
            ).update({"status": new_slot_status, "updated_at": now}, synchronize_session=False)

    record_audit_log(
        db,
        actor_user_id=therapist.id,
        target_user_id=appt.patient_id,
        action=audit_action,
        resource_type="appointment",
        resource_id=appt.id,
        details={"booking_reference": appt.booking_reference, "block_slot": block_slot},
    )

    db.commit()
    db.refresh(appt)
    patient = db.query(User).filter(User.id == appt.patient_id).first()
    profile = db.query(TherapistProfile).filter(TherapistProfile.user_id == therapist.id).first()
    return _serialize_appointment(appt, patient, therapist, profile)
