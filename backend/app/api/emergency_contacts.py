from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.security import get_current_user
from app.database.database import get_db
from app.database.models import EmergencyContact, User
from app.schemas.emergency_contacts import (
    EmergencyContactCreate,
    EmergencyContactListResponse,
    EmergencyContactResponse,
    EmergencyContactUpdate,
)
from app.services.audit_service import record_audit_log

router = APIRouter(prefix="/emergency-contacts", tags=["Emergency Contacts"])

EMERGENCY_PRIVACY_NOTICE = (
    "Your emergency/guardian contacts are stored privately for your own quick reference and "
    "user-initiated click-to-call only. They are private from therapists by default, are never "
    "accessed by the AI chatbot, and MindCare AI never automatically calls, texts, or notifies "
    "your contacts based on chat messages or assessment scores."
)


def _serialize_contact(contact: EmergencyContact) -> EmergencyContactResponse:
    dial_number = f"{contact.country_code}{contact.mobile_number}"
    alt_dial = (
        f"{contact.alt_country_code}{contact.alt_mobile_number}"
        if contact.alt_country_code and contact.alt_mobile_number
        else None
    )
    return EmergencyContactResponse(
        id=contact.id,
        full_name=contact.full_name,
        relationship=contact.contact_relationship,
        country_code=contact.country_code,
        mobile_number=contact.mobile_number,
        alt_country_code=contact.alt_country_code,
        alt_mobile_number=contact.alt_mobile_number,
        dial_number=dial_number,
        alt_dial_number=alt_dial,
        authorization_confirmed=contact.authorization_confirmed,
        authorization_confirmed_at=contact.authorization_confirmed_at,
        is_primary=contact.is_primary,
        created_at=contact.created_at,
        updated_at=contact.updated_at,
    )


@router.get("", response_model=EmergencyContactListResponse)
def list_emergency_contacts(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    contacts = (
        db.query(EmergencyContact)
        .filter(EmergencyContact.user_id == current_user.id)
        .order_by(EmergencyContact.is_primary.desc(), EmergencyContact.created_at.desc())
        .all()
    )
    return EmergencyContactListResponse(
        contacts=[_serialize_contact(c) for c in contacts],
        privacy_notice=EMERGENCY_PRIVACY_NOTICE,
    )


@router.post("", response_model=EmergencyContactResponse, status_code=status.HTTP_201_CREATED)
def create_emergency_contact(
    payload: EmergencyContactCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    existing_count = (
        db.query(EmergencyContact)
        .filter(EmergencyContact.user_id == current_user.id)
        .count()
    )
    if existing_count >= 5:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You can store up to 5 emergency contacts.",
        )

    make_primary = payload.is_primary or existing_count == 0
    if make_primary:
        db.query(EmergencyContact).filter(
            EmergencyContact.user_id == current_user.id,
            EmergencyContact.is_primary.is_(True),
        ).update({"is_primary": False})

    contact = EmergencyContact(
        user_id=current_user.id,
        full_name=payload.full_name,
        contact_relationship=payload.relationship,
        country_code=payload.country_code,
        mobile_number=payload.mobile_number,
        alt_country_code=payload.alt_country_code,
        alt_mobile_number=payload.alt_mobile_number,
        authorization_confirmed=payload.authorization_confirmed,
        authorization_confirmed_at=datetime.now(timezone.utc),
        is_primary=make_primary,
    )
    db.add(contact)
    db.flush()

    record_audit_log(
        db,
        actor_user_id=current_user.id,
        target_user_id=current_user.id,
        action="emergency_contact_created",
        resource_type="emergency_contact",
        resource_id=contact.id,
        details={"relationship": contact.contact_relationship, "is_primary": contact.is_primary},
    )

    db.commit()
    db.refresh(contact)
    return _serialize_contact(contact)


@router.put("/{contact_id}", response_model=EmergencyContactResponse)
def update_emergency_contact(
    contact_id: int,
    payload: EmergencyContactUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    contact = (
        db.query(EmergencyContact)
        .filter(
            EmergencyContact.id == contact_id,
            EmergencyContact.user_id == current_user.id,
        )
        .first()
    )
    if contact is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Emergency contact not found.",
        )

    if payload.is_primary and not contact.is_primary:
        db.query(EmergencyContact).filter(
            EmergencyContact.user_id == current_user.id,
            EmergencyContact.id != contact.id,
            EmergencyContact.is_primary.is_(True),
        ).update({"is_primary": False})

    contact.full_name = payload.full_name
    contact.contact_relationship = payload.relationship
    contact.country_code = payload.country_code
    contact.mobile_number = payload.mobile_number
    contact.alt_country_code = payload.alt_country_code
    contact.alt_mobile_number = payload.alt_mobile_number
    contact.authorization_confirmed = payload.authorization_confirmed
    contact.authorization_confirmed_at = datetime.now(timezone.utc)
    contact.is_primary = payload.is_primary

    record_audit_log(
        db,
        actor_user_id=current_user.id,
        target_user_id=current_user.id,
        action="emergency_contact_updated",
        resource_type="emergency_contact",
        resource_id=contact.id,
        details={"relationship": contact.contact_relationship, "is_primary": contact.is_primary},
    )

    db.commit()
    db.refresh(contact)
    return _serialize_contact(contact)


@router.delete("/{contact_id}")
def delete_emergency_contact(
    contact_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    contact = (
        db.query(EmergencyContact)
        .filter(
            EmergencyContact.id == contact_id,
            EmergencyContact.user_id == current_user.id,
        )
        .first()
    )
    if contact is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Emergency contact not found.",
        )

    was_primary = contact.is_primary
    db.delete(contact)
    db.flush()

    if was_primary:
        replacement = (
            db.query(EmergencyContact)
            .filter(EmergencyContact.user_id == current_user.id)
            .order_by(EmergencyContact.created_at.desc())
            .first()
        )
        if replacement:
            replacement.is_primary = True

    record_audit_log(
        db,
        actor_user_id=current_user.id,
        target_user_id=current_user.id,
        action="emergency_contact_deleted",
        resource_type="emergency_contact",
        resource_id=contact_id,
    )

    db.commit()
    return {"message": "Emergency contact deleted.", "id": contact_id}
