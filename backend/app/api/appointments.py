from datetime import date
from typing import List, Optional

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.security import (
    get_current_patient_user,
    get_current_therapist_user,
    get_current_user,
)
from app.database.database import get_db
from app.database.models import User
from app.schemas.appointments import (
    AppointmentBookingConfirmation,
    AppointmentBookRequest,
    AppointmentCancelRequest,
    AppointmentListResponse,
    AppointmentRescheduleRequest,
    AppointmentResponse,
    AppointmentSlotBatchCreate,
    AppointmentSlotCreate,
    AppointmentSlotResponse,
    AppointmentSlotUpdate,
    AppointmentTherapistSummary,
    TherapistAppointmentStatusRequest,
    TherapistAvailabilityResponse,
)
from app.services import appointment_service

router = APIRouter(prefix="/appointments", tags=["Appointment Slot Booking"])


# ---------------------------------------------------------------------------
# User / Patient Discovery, Availability, Booking & Management
# ---------------------------------------------------------------------------


@router.get("/therapists", response_model=List[AppointmentTherapistSummary])
def list_available_therapists(
    search: Optional[str] = Query(None, max_length=100),
    specialization: Optional[str] = Query(None, max_length=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """List therapists accepting appointments along with upcoming available slot counts."""
    return appointment_service.list_therapists_for_booking(
        db, current_user, search=search, specialization=specialization
    )


@router.get("/therapists/{therapist_id}/slots", response_model=TherapistAvailabilityResponse)
def get_therapist_available_slots(
    therapist_id: int,
    slot_date: Optional[date] = Query(None, alias="date"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Return available appointment dates and time slots for a specific therapist."""
    return appointment_service.get_therapist_availability(
        db, current_user, therapist_id, selected_date=slot_date
    )


@router.post(
    "",
    response_model=AppointmentBookingConfirmation,
    status_code=status.HTTP_201_CREATED,
)
def book_appointment(
    payload: AppointmentBookRequest,
    current_user: User = Depends(get_current_patient_user),
    db: Session = Depends(get_db),
):
    """Book an available therapist appointment slot atomically."""
    appointment = appointment_service.book_appointment(db, current_user, payload)
    return AppointmentBookingConfirmation(
        message="Appointment confirmed! Your time slot has been reserved.",
        appointment=appointment,
    )


@router.get("/my", response_model=AppointmentListResponse)
def get_my_appointments(
    current_user: User = Depends(get_current_patient_user),
    db: Session = Depends(get_db),
):
    """Return the authenticated user's upcoming and previous appointments."""
    return appointment_service.list_patient_appointments(db, current_user)


@router.post("/{appointment_id}/cancel", response_model=AppointmentResponse)
def cancel_my_appointment(
    appointment_id: int,
    payload: AppointmentCancelRequest = AppointmentCancelRequest(),
    current_user: User = Depends(get_current_patient_user),
    db: Session = Depends(get_db),
):
    """Cancel an upcoming booked appointment and release its time slot."""
    return appointment_service.cancel_patient_appointment(
        db,
        current_user,
        appointment_id,
        cancellation_reason=payload.cancellation_reason,
    )


@router.post("/{appointment_id}/reschedule", response_model=AppointmentBookingConfirmation)
def reschedule_my_appointment(
    appointment_id: int,
    payload: AppointmentRescheduleRequest,
    current_user: User = Depends(get_current_patient_user),
    db: Session = Depends(get_db),
):
    """Reschedule an upcoming booked appointment to another available time slot."""
    appointment = appointment_service.reschedule_patient_appointment(
        db,
        current_user,
        appointment_id,
        new_slot_id=payload.new_slot_id,
        reason=payload.reason,
    )
    return AppointmentBookingConfirmation(
        message="Appointment rescheduled! Your updated time slot is confirmed.",
        appointment=appointment,
    )


# ---------------------------------------------------------------------------
# Therapist Slot & Appointment Management Portal Endpoints
# ---------------------------------------------------------------------------


@router.get("/therapist/slots", response_model=List[AppointmentSlotResponse])
def list_my_therapist_slots(
    slot_date: Optional[date] = Query(None, alias="date"),
    slot_status: Optional[str] = Query(None, alias="status"),
    current_user: User = Depends(get_current_therapist_user),
    db: Session = Depends(get_db),
):
    """List appointment slots created by the authenticated therapist."""
    return appointment_service.list_therapist_slots(
        db, current_user, slot_date=slot_date, slot_status=slot_status
    )


@router.post(
    "/therapist/slots",
    response_model=AppointmentSlotResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_therapist_slot(
    payload: AppointmentSlotCreate,
    current_user: User = Depends(get_current_therapist_user),
    db: Session = Depends(get_db),
):
    """Create a single available appointment slot."""
    return appointment_service.create_therapist_slot(db, current_user, payload)


@router.post("/therapist/slots/batch", status_code=status.HTTP_201_CREATED)
def batch_create_therapist_slots(
    payload: AppointmentSlotBatchCreate,
    current_user: User = Depends(get_current_therapist_user),
    db: Session = Depends(get_db),
):
    """Generate multiple non-overlapping appointment slots across a date range."""
    return appointment_service.create_therapist_slots_batch(db, current_user, payload)


@router.patch("/therapist/slots/{slot_id}", response_model=AppointmentSlotResponse)
def update_therapist_slot(
    slot_id: int,
    payload: AppointmentSlotUpdate,
    current_user: User = Depends(get_current_therapist_user),
    db: Session = Depends(get_db),
):
    """Block, unblock, or update metadata on an unbooked slot."""
    return appointment_service.update_therapist_slot(db, current_user, slot_id, payload)


@router.delete("/therapist/slots/{slot_id}")
def delete_therapist_slot(
    slot_id: int,
    current_user: User = Depends(get_current_therapist_user),
    db: Session = Depends(get_db),
):
    """Delete an unbooked appointment slot."""
    return appointment_service.delete_therapist_slot(db, current_user, slot_id)


@router.get("/therapist/appointments", response_model=AppointmentListResponse)
def list_therapist_appointments(
    current_user: User = Depends(get_current_therapist_user),
    db: Session = Depends(get_db),
):
    """List upcoming and previous appointments booked with the authenticated therapist."""
    return appointment_service.list_therapist_appointments(db, current_user)


@router.post("/therapist/appointments/{appointment_id}/status", response_model=AppointmentResponse)
def update_therapist_appointment_status(
    appointment_id: int,
    payload: TherapistAppointmentStatusRequest,
    current_user: User = Depends(get_current_therapist_user),
    db: Session = Depends(get_db),
):
    """Mark a booked appointment as completed or cancel it."""
    return appointment_service.update_therapist_appointment_status(
        db,
        current_user,
        appointment_id,
        action=payload.action,
        reason=payload.reason,
        block_slot=payload.block_slot,
    )
