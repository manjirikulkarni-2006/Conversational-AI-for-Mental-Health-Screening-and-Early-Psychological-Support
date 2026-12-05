from datetime import datetime, timezone

from sqlalchemy import (
    JSON,
    Boolean,
    Column,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship

from app.database.database import Base


def utcnow():
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    full_name = Column(String(150), nullable=False)
    email = Column(String(255), unique=True, index=True, nullable=False)
    hashed_password = Column(String(255), nullable=False)
    role = Column(String(20), default="user", nullable=False)  # user | therapist
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    preferences = relationship(
        "UserPreference",
        back_populates="user",
        uselist=False,
        cascade="all, delete-orphan",
    )
    consent_settings = relationship(
        "UserConsentSetting",
        back_populates="user",
        uselist=False,
        cascade="all, delete-orphan",
    )
    conversations = relationship(
        "Conversation",
        back_populates="user",
        cascade="all, delete-orphan",
    )
    memories = relationship(
        "ConversationMemory",
        back_populates="user",
        cascade="all, delete-orphan",
    )
    mood_entries = relationship(
        "MoodEntry",
        back_populates="user",
        cascade="all, delete-orphan",
    )
    assessments = relationship(
        "Assessment",
        back_populates="user",
        cascade="all, delete-orphan",
    )
    exercise_sessions = relationship(
        "CBTExerciseSession",
        back_populates="user",
        cascade="all, delete-orphan",
    )
    activity_plans = relationship(
        "ActivityPlan",
        back_populates="user",
        cascade="all, delete-orphan",
    )
    exercise_feedback = relationship(
        "ExerciseFeedback",
        back_populates="user",
        cascade="all, delete-orphan",
    )
    emergency_contacts = relationship(
        "EmergencyContact",
        back_populates="user",
        cascade="all, delete-orphan",
    )
    therapist_profile = relationship(
        "TherapistProfile",
        back_populates="user",
        uselist=False,
        cascade="all, delete-orphan",
    )
    video_interactions = relationship(
        "UserVideoInteraction",
        back_populates="user",
        cascade="all, delete-orphan",
    )
    audio_favorites = relationship(
        "AudioFavorite",
        back_populates="user",
        cascade="all, delete-orphan",
    )
    audio_play_history = relationship(
        "AudioPlayHistory",
        back_populates="user",
        cascade="all, delete-orphan",
    )
    therapy_reports = relationship(
        "TherapyReport",
        back_populates="user",
        cascade="all, delete-orphan",
    )


class UserPreference(Base):
    __tablename__ = "user_preferences"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)
    preferred_language = Column(String(32), default="en", nullable=False)
    theme_tone = Column(String(32), default="lavender-sage", nullable=False)
    check_in_frequency = Column(String(32), default="daily", nullable=False)
    daily_reminder_enabled = Column(Boolean, default=False, nullable=False)
    show_rag_sources = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    user = relationship("User", back_populates="preferences")


class UserConsentSetting(Base):
    __tablename__ = "user_consent_settings"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)
    privacy_consent = Column(Boolean, default=False, nullable=False)
    privacy_consent_at = Column(DateTime(timezone=True), nullable=True)
    memory_enabled = Column(Boolean, default=False, nullable=False)
    allow_mood_context = Column(Boolean, default=True, nullable=False)
    allow_assessment_context = Column(Boolean, default=True, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    user = relationship("User", back_populates="consent_settings")


class Conversation(Base):
    __tablename__ = "conversations"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    title = Column(String(200), default="New Support Conversation", nullable=False)
    is_archived = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    user = relationship("User", back_populates="conversations")
    messages = relationship(
        "Message",
        back_populates="conversation",
        cascade="all, delete-orphan",
        order_by="Message.created_at",
    )
    memories = relationship(
        "ConversationMemory",
        back_populates="conversation",
        cascade="all, delete-orphan",
    )


class Message(Base):
    __tablename__ = "messages"

    id = Column(Integer, primary_key=True, index=True)
    conversation_id = Column(
        Integer, ForeignKey("conversations.id", ondelete="CASCADE"), index=True, nullable=False
    )
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    role = Column(String(20), nullable=False)  # user | assistant | safety
    content = Column(Text, nullable=False)
    is_safety_triggered = Column(Boolean, default=False, nullable=False)
    safety_level = Column(String(20), default="none", nullable=False)
    safety_metadata = Column(JSON, nullable=True)
    sources = Column(JSON, nullable=True)
    recommendations = Column(JSON, nullable=True)
    model_used = Column(String(100), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, index=True, nullable=False)

    conversation = relationship("Conversation", back_populates="messages")


class ConversationMemory(Base):
    __tablename__ = "conversation_memories"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    conversation_id = Column(
        Integer, ForeignKey("conversations.id", ondelete="SET NULL"), nullable=True
    )
    summary = Column(Text, nullable=False)
    key_concerns = Column(JSON, default=list, nullable=False)
    approved_by_user = Column(Boolean, default=True, nullable=False)
    source_type = Column(String(32), default="auto_summary", nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    user = relationship("User", back_populates="memories")
    conversation = relationship("Conversation", back_populates="memories")


class MoodEntry(Base):
    __tablename__ = "mood_entries"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    mood_label = Column(String(50), nullable=False)
    mood_score = Column(Integer, nullable=False)  # 1 to 10
    energy_level = Column(Integer, nullable=True)  # 1 to 10
    journal_text = Column(Text, nullable=True)
    triggers = Column(JSON, default=list, nullable=False)
    recorded_at = Column(DateTime(timezone=True), default=utcnow, index=True, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    user = relationship("User", back_populates="mood_entries")


class Assessment(Base):
    __tablename__ = "assessments"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    assessment_type = Column(String(20), nullable=False)  # PHQ-9 | GAD-7
    status = Column(String(20), default="in_progress", nullable=False)  # in_progress | completed
    total_score = Column(Integer, nullable=True)
    severity_level = Column(String(50), nullable=True)
    interpretation = Column(Text, nullable=True)
    item9_flagged = Column(Boolean, default=False, nullable=False)
    started_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    completed_at = Column(DateTime(timezone=True), nullable=True)

    user = relationship("User", back_populates="assessments")
    responses = relationship(
        "AssessmentResponse",
        back_populates="assessment",
        cascade="all, delete-orphan",
        order_by="AssessmentResponse.question_index",
    )


class AssessmentResponse(Base):
    __tablename__ = "assessment_responses"
    __table_args__ = (
        UniqueConstraint("assessment_id", "question_index", name="uq_assessment_question"),
    )

    id = Column(Integer, primary_key=True, index=True)
    assessment_id = Column(
        Integer, ForeignKey("assessments.id", ondelete="CASCADE"), index=True, nullable=False
    )
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    question_index = Column(Integer, nullable=False)
    question_text = Column(Text, nullable=False)
    response_value = Column(Integer, nullable=False)  # 0 to 3
    response_label = Column(String(100), nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    assessment = relationship("Assessment", back_populates="responses")


class CBTExerciseSession(Base):
    __tablename__ = "cbt_exercise_sessions"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    exercise_id = Column(String(80), nullable=False)
    category = Column(String(50), index=True, nullable=False)
    title = Column(String(150), nullable=False)
    status = Column(String(20), default="in_progress", nullable=False)  # in_progress | completed
    duration_seconds = Column(Integer, nullable=True)
    session_data = Column(JSON, default=dict, nullable=False)
    started_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    completed_at = Column(DateTime(timezone=True), nullable=True)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    user = relationship("User", back_populates="exercise_sessions")
    feedback_entries = relationship(
        "ExerciseFeedback",
        back_populates="exercise_session",
        cascade="all, delete-orphan",
    )


class ActivityPlan(Base):
    __tablename__ = "activity_plans"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    exercise_session_id = Column(
        Integer, ForeignKey("cbt_exercise_sessions.id", ondelete="SET NULL"), nullable=True
    )
    activity_name = Column(String(200), nullable=False)
    goal_description = Column(Text, nullable=True)
    planned_date = Column(Date, nullable=True)
    status = Column(String(20), default="planned", nullable=False)  # planned | completed | skipped
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    user = relationship("User", back_populates="activity_plans")


class ExerciseFeedback(Base):
    __tablename__ = "exercise_feedback"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    exercise_session_id = Column(
        Integer, ForeignKey("cbt_exercise_sessions.id", ondelete="CASCADE"), index=True, nullable=False
    )
    helpfulness_rating = Column(Integer, nullable=False)  # 1 to 5
    mood_before = Column(Integer, nullable=True)
    mood_after = Column(Integer, nullable=True)
    feedback_notes = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    user = relationship("User", back_populates="exercise_feedback")
    exercise_session = relationship("CBTExerciseSession", back_populates="feedback_entries")


Index("ix_mood_user_recorded", MoodEntry.user_id, MoodEntry.recorded_at)
Index("ix_assessment_user_type", Assessment.user_id, Assessment.assessment_type)


class EmergencyContact(Base):
    __tablename__ = "emergency_contacts"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    name = Column(String(150), nullable=False)
    relationship_label = Column("relationship", String(80), nullable=False)
    country_code = Column(String(12), nullable=False)
    primary_phone = Column(String(30), nullable=False)
    alternative_phone = Column(String(30), nullable=True)
    consent_confirmed = Column(Boolean, default=True, nullable=False)
    consent_confirmed_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    notes = Column(String(300), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    user = relationship("User", back_populates="emergency_contacts")


class VideoResource(Base):
    __tablename__ = "video_resources"

    id = Column(Integer, primary_key=True, index=True)
    youtube_id = Column(String(32), unique=True, index=True, nullable=False)
    title = Column(String(300), nullable=False)
    channel_name = Column(String(150), nullable=False)
    description = Column(Text, default="", nullable=False)
    category = Column(String(60), index=True, nullable=False)
    duration_seconds = Column(Integer, nullable=True)
    duration_label = Column(String(24), default="", nullable=False)
    thumbnail_url = Column(String(500), nullable=False)
    watch_url = Column(String(500), nullable=False)
    embed_url = Column(String(500), nullable=False)
    source_type = Column(String(30), default="curated", nullable=False)  # curated | youtube_api
    tags = Column(JSON, default=list, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    interactions = relationship(
        "UserVideoInteraction",
        back_populates="video",
        cascade="all, delete-orphan",
    )


class UserVideoInteraction(Base):
    __tablename__ = "user_video_interactions"
    __table_args__ = (
        UniqueConstraint("user_id", "video_id", name="uq_user_video_interaction"),
    )

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    video_id = Column(Integer, ForeignKey("video_resources.id", ondelete="CASCADE"), index=True, nullable=False)
    is_saved = Column(Boolean, default=False, nullable=False)
    watched_at = Column(DateTime(timezone=True), nullable=True)
    watch_count = Column(Integer, default=0, nullable=False)
    feedback = Column(String(20), nullable=True)  # helpful | not_helpful
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    user = relationship("User", back_populates="video_interactions")
    video = relationship("VideoResource", back_populates="interactions")


class AudioTrack(Base):
    __tablename__ = "audio_tracks"

    id = Column(Integer, primary_key=True, index=True)
    slug = Column(String(80), unique=True, index=True, nullable=False)
    title = Column(String(200), nullable=False)
    description = Column(Text, default="", nullable=False)
    category = Column(String(60), index=True, nullable=False)
    duration_seconds = Column(Integer, nullable=False)
    duration_label = Column(String(24), nullable=False)
    license_type = Column(String(120), default="Original MindCare Audio (CC0)", nullable=False)
    source_reference = Column(String(300), nullable=False)
    tags = Column(JSON, default=list, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    favorites = relationship("AudioFavorite", back_populates="audio", cascade="all, delete-orphan")
    plays = relationship("AudioPlayHistory", back_populates="audio", cascade="all, delete-orphan")


class AudioFavorite(Base):
    __tablename__ = "audio_favorites"
    __table_args__ = (
        UniqueConstraint("user_id", "audio_id", name="uq_user_audio_favorite"),
    )

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    audio_id = Column(Integer, ForeignKey("audio_tracks.id", ondelete="CASCADE"), index=True, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    user = relationship("User", back_populates="audio_favorites")
    audio = relationship("AudioTrack", back_populates="favorites")


class AudioPlayHistory(Base):
    __tablename__ = "audio_play_history"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    audio_id = Column(Integer, ForeignKey("audio_tracks.id", ondelete="CASCADE"), index=True, nullable=False)
    played_at = Column(DateTime(timezone=True), default=utcnow, index=True, nullable=False)
    duration_listened_seconds = Column(Integer, default=0, nullable=False)

    user = relationship("User", back_populates="audio_play_history")
    audio = relationship("AudioTrack", back_populates="plays")


class TherapistProfile(Base):
    __tablename__ = "therapist_profiles"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)
    qualifications = Column(String(255), default="", nullable=False)
    specializations = Column(JSON, default=list, nullable=False)
    bio = Column(Text, default="", nullable=False)
    license_number = Column(String(100), nullable=True)
    issuing_authority = Column(String(150), nullable=True)
    years_experience = Column(Integer, default=0, nullable=False)
    languages = Column(JSON, default=lambda: ["English"], nullable=False)
    verification_status = Column(String(30), default="unverified", nullable=False)  # unverified | pending_review | verified | rejected
    verification_submitted_at = Column(DateTime(timezone=True), nullable=True)
    verified_at = Column(DateTime(timezone=True), nullable=True)
    verification_notes = Column(Text, nullable=True)
    availability_status = Column(String(30), default="available", nullable=False)  # available | busy | offline
    availability_hours = Column(String(200), default="Mon-Fri, 10:00 AM - 6:00 PM", nullable=False)
    contact_country_code = Column(String(12), default="+91", nullable=False)
    contact_phone = Column(String(30), nullable=True)
    contact_visibility = Column(String(30), default="hidden", nullable=False)  # hidden | connected_patients | public
    is_accepting_patients = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    user = relationship("User", back_populates="therapist_profile")


class TherapistConnection(Base):
    __tablename__ = "therapist_connections"
    __table_args__ = (
        UniqueConstraint("patient_id", "therapist_id", name="uq_patient_therapist_connection"),
    )

    id = Column(Integer, primary_key=True, index=True)
    patient_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    therapist_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    status = Column(String(20), default="pending", index=True, nullable=False)  # pending | accepted | rejected | ended
    request_note = Column(Text, nullable=True)
    share_screening_summary = Column(Boolean, default=False, nullable=False)
    share_mood_summary = Column(Boolean, default=False, nullable=False)
    responded_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    patient = relationship("User", foreign_keys=[patient_id])
    therapist = relationship("User", foreign_keys=[therapist_id])
    messages = relationship(
        "TherapistMessage",
        back_populates="connection",
        cascade="all, delete-orphan",
        order_by="TherapistMessage.created_at",
    )
    appointments = relationship(
        "AppointmentRequest",
        back_populates="connection",
        cascade="all, delete-orphan",
        order_by="AppointmentRequest.created_at.desc()",
    )


class TherapistMessage(Base):
    __tablename__ = "therapist_messages"

    id = Column(Integer, primary_key=True, index=True)
    connection_id = Column(
        Integer, ForeignKey("therapist_connections.id", ondelete="CASCADE"), index=True, nullable=False
    )
    sender_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    recipient_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    content = Column(Text, nullable=False)
    is_read = Column(Boolean, default=False, nullable=False)
    read_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, index=True, nullable=False)

    connection = relationship("TherapistConnection", back_populates="messages")
    sender = relationship("User", foreign_keys=[sender_id])
    recipient = relationship("User", foreign_keys=[recipient_id])


class AppointmentRequest(Base):
    __tablename__ = "appointment_requests"

    id = Column(Integer, primary_key=True, index=True)
    connection_id = Column(
        Integer, ForeignKey("therapist_connections.id", ondelete="CASCADE"), index=True, nullable=False
    )
    patient_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    therapist_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    preferred_datetime = Column(String(120), nullable=False)
    appointment_type = Column(String(30), default="video", nullable=False)  # video | phone | in_person
    notes = Column(Text, nullable=True)
    status = Column(String(20), default="requested", nullable=False)  # requested | confirmed | declined | cancelled
    therapist_response_note = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    connection = relationship("TherapistConnection", back_populates="appointments")
    patient = relationship("User", foreign_keys=[patient_id])
    therapist = relationship("User", foreign_keys=[therapist_id])


class TherapyReport(Base):
    __tablename__ = "therapy_reports"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    title = Column(String(200), nullable=False)
    date_from = Column(Date, nullable=False)
    date_to = Column(Date, nullable=False)
    report_payload = Column(JSON, nullable=False)
    file_path = Column(String(500), nullable=False)
    included_sections = Column(JSON, default=list, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, index=True, nullable=False)

    user = relationship("User", back_populates="therapy_reports")
    shares = relationship("ReportShare", back_populates="report", cascade="all, delete-orphan")


class ReportShare(Base):
    __tablename__ = "report_shares"

    id = Column(Integer, primary_key=True, index=True)
    report_id = Column(
        Integer, ForeignKey("therapy_reports.id", ondelete="CASCADE"), index=True, nullable=False
    )
    patient_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    therapist_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    consent_confirmed = Column(Boolean, default=False, nullable=False)
    consent_confirmed_at = Column(DateTime(timezone=True), nullable=False)
    shared_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    revoked_at = Column(DateTime(timezone=True), nullable=True)
    patient_note = Column(Text, nullable=True)

    report = relationship("TherapyReport", back_populates="shares")
    patient = relationship("User", foreign_keys=[patient_id])
    therapist = relationship("User", foreign_keys=[therapist_id])


Index("ix_therapist_msg_conn_created", TherapistMessage.connection_id, TherapistMessage.created_at)
Index("ix_report_share_therapist", ReportShare.therapist_id, ReportShare.revoked_at)
