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
from app.database.models import TherapistProfile, User, UserConsentSetting, UserPreference
from app.schemas.auth import (
    TokenResponse,
    UserLoginRequest,
    UserRegisterRequest,
    UserResponse,
)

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
        memory_enabled=payload.memory_enabled,
        allow_mood_context=True,
        allow_assessment_context=True,
    )
    db.add(prefs)
    db.add(consent)

    if payload.role == "therapist":
        now = datetime.now(timezone.utc)
        has_license = bool((payload.license_number or "").strip())
        therapist_profile = TherapistProfile(
            user_id=user.id,
            qualifications=(payload.qualifications or "").strip(),
            specializations=[s.strip() for s in (payload.specializations or []) if s and s.strip()],
            license_number=(payload.license_number or "").strip() or None,
            issuing_authority=(payload.issuing_authority or "").strip() or None,
            verification_status="pending_review" if has_license else "unverified",
            verification_submitted_at=now if has_license else None,
        )
        db.add(therapist_profile)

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
