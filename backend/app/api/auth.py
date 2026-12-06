from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.security import (
    create_access_token,
    get_current_user,
    hash_password,
    verify_password,
)
from app.database.database import get_db
from app.database.models import (
    EmergencyContact,
    TherapistProfile,
    User,
    UserConsentSetting,
    UserPreference,
)
from app.schemas.auth import (
    TokenResponse,
    UserLoginRequest,
    UserRegisterRequest,
    UserResponse,
)
from app.schemas.emergency_contacts import normalize_country_code, normalize_phone_number

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register(payload: UserRegisterRequest, db: Session = Depends(get_db)):
    normalized_email = payload.email.strip().lower()
    existing = db.query(User).filter(User.email == normalized_email).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    user = User(
        full_name=payload.full_name,
        email=normalized_email,
        hashed_password=hash_password(payload.password),
        role=payload.role,
        is_active=True,
    )
    db.add(user)
    db.flush()

    prefs = UserPreference(user_id=user.id)
    consent = UserConsentSetting(
        user_id=user.id,
        privacy_consent=payload.privacy_consent,
        privacy_consent_at=datetime.now(timezone.utc),
        memory_enabled=payload.memory_enabled if payload.role == "user" else False,
        allow_mood_context=True,
        allow_assessment_context=True,
    )
    db.add(prefs)
    db.add(consent)

    if payload.role == "user" and payload.emergency_contact is not None:
        ec = payload.emergency_contact
        db.add(
            EmergencyContact(
                user_id=user.id,
                full_name=ec.full_name,
                contact_relationship=ec.relationship,
                country_code=ec.country_code,
                mobile_number=ec.mobile_number,
                alt_country_code=ec.alt_country_code,
                alt_mobile_number=ec.alt_mobile_number,
                authorization_confirmed=ec.authorization_confirmed,
                authorization_confirmed_at=datetime.now(timezone.utc),
                is_primary=True,
            )
        )

    if payload.role == "therapist":
        tp = payload.therapist_profile
        phone_num = None
        phone_cc = None
        share_phone = False
        if tp and tp.professional_phone_number:
            try:
                phone_num = normalize_phone_number(
                    tp.professional_phone_number, "Professional contact number"
                )
                phone_cc = normalize_country_code(tp.professional_phone_country_code or "+91")
                share_phone = bool(tp.share_contact_number and phone_num)
            except ValueError as exc:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail=str(exc),
                ) from exc
        elif tp and tp.share_contact_number:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Please provide a professional contact number before sharing it.",
            )

        db.add(
            TherapistProfile(
                user_id=user.id,
                qualifications=(tp.qualifications.strip() if tp and tp.qualifications else ""),
                specializations=(
                    [s.strip() for s in tp.specializations if s and s.strip()][:15]
                    if tp and tp.specializations
                    else []
                ),
                professional_description=(
                    tp.professional_description.strip()
                    if tp and tp.professional_description
                    else ""
                ),
                license_number=(
                    tp.license_number.strip() if tp and tp.license_number else None
                ),
                verification_status="pending_verification",
                availability=(tp.availability.strip() if tp and tp.availability else None),
                professional_phone_country_code=phone_cc,
                professional_phone_number=phone_num,
                share_contact_number=share_phone,
                is_accepting_patients=True,
            )
        )

    db.commit()
    db.refresh(user)

    token = create_access_token(subject=user.id)
    return TokenResponse(access_token=token, user=UserResponse.model_validate(user))


@router.post("/login", response_model=TokenResponse)
def login(payload: UserLoginRequest, db: Session = Depends(get_db)):
    normalized_email = payload.email.strip().lower()
    user = db.query(User).filter(User.email == normalized_email).first()
    if not user or not verify_password(payload.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is deactivated.",
        )

    token = create_access_token(subject=user.id)
    return TokenResponse(access_token=token, user=UserResponse.model_validate(user))


@router.post("/logout")
def logout(current_user: User = Depends(get_current_user)):
    # Stateless JWT logout acknowledgment; frontend clears token cleanly.
    return {"message": "Logged out successfully.", "user_id": current_user.id}


@router.get("/me", response_model=UserResponse)
def me(current_user: User = Depends(get_current_user)):
    return UserResponse.model_validate(current_user)
