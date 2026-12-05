from datetime import datetime, timezone
from typing import List

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.security import get_current_user
from app.database.database import get_db
from app.database.models import EmergencyContact, User
from app.schemas.emergency import (
    EmergencyContactCreate,
    EmergencyContactResponse,
    EmergencyContactUpdate,
)

router = APIRouter(prefix="/emergency-contacts", tags=["Emergency Contacts"])


def _to_response(contact: EmergencyContact) -> EmergencyContactResponse:
    return EmergencyContactResponse(
        id=contact.id,
        name=contact.name,
        relationship=contact.relationship_label,
        country_code=contact.country_code,
        primary_phone=contact.primary_phone,
        alternative_phone=contact.alternative_phone,
        consent_confirmed=contact.consent_confirmed,
        consent_confirmed_at=contact.consent_confirmed_at,
        notes=contact.notes,
        created_at=contact.created_at,
        updated_at=contact.updated_at,
    )


@router.get("", response_model=List[EmergencyContactResponse])
def list_emergency_contacts(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Return only the authenticated user's private emergency/guardian contacts."""
    contacts = (
        db.query(EmergencyContact)
        .filter(EmergencyContact.user_id == current_user.id)
        .order_by(EmergencyContact.created_at.asc())
        .all()
    )
    return [_to_response(c) for c in contacts]


@router.post("", response_model=EmergencyContactResponse, status_code=status.HTTP_201_CREATED)
def create_emergency_contact(
    payload: EmergencyContactCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Create a private emergency/guardian contact for the authenticated user.
    Contacts are never shared with therapists and never auto-notified by AI or assessments.
    """
    contact = EmergencyContact(
        user_id=current_user.id,
        name=payload.name,
        relationship_label=payload.relationship,
        country_code=payload.country_code,
        primary_phone=payload.primary_phone,
        alternative_phone=payload.alternative_phone,
        consent_confirmed=True,
        consent_confirmed_at=datetime.now(timezone.utc),
        notes=payload.notes.strip() if payload.notes else None,
    )
    db.add(contact)
    db.commit()
    db.refresh(contact)
    return _to_response(contact)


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

    if payload.name is not None:
        cleaned = payload.name.strip()
        if len(cleaned) < 2:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Name must be at least 2 characters.",
            )
        contact.name = cleaned
    if payload.relationship is not None:
        cleaned_rel = payload.relationship.strip()
        if len(cleaned_rel) < 2:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Relationship must be at least 2 characters.",
            )
        contact.relationship_label = cleaned_rel
    if payload.country_code is not None:
        contact.country_code = payload.country_code
    if payload.primary_phone is not None:
        contact.primary_phone = payload.primary_phone
    if payload.alternative_phone is not None or (
        "alternative_phone" in payload.model_fields_set and payload.alternative_phone is None
    ):
        contact.alternative_phone = payload.alternative_phone
    if payload.notes is not None or ("notes" in payload.model_fields_set and payload.notes is None):
        contact.notes = payload.notes.strip() if payload.notes else None
    if payload.consent_confirmed is True:
        contact.consent_confirmed = True
        contact.consent_confirmed_at = datetime.now(timezone.utc)

    db.commit()
    db.refresh(contact)
    return _to_response(contact)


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

    db.delete(contact)
    db.commit()
    return {"message": "Emergency contact deleted.", "contact_id": contact_id}
