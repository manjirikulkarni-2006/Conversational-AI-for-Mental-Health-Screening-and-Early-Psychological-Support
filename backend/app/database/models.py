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
    text,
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
    role = Column(String(20), default="user", nullable=False, index=True)  # user | therapist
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
        order_by="EmergencyContact.is_primary.desc(), EmergencyContact.created_at.desc()",
    )
    therapist_profile = relationship(
        "TherapistProfile",
        back_populates="user",
        uselist=False,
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
    full_name = Column(String(150), nullable=False)
    contact_relationship = Column(String(80), nullable=False)
    country_code = Column(String(10), nullable=False)
    mobile_number = Column(String(25), nullable=False)
    alt_country_code = Column(String(10), nullable=True)
    alt_mobile_number = Column(String(25), nullable=True)
    authorization_confirmed = Column(Boolean, default=True, nullable=False)
    authorization_confirmed_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    is_primary = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    user = relationship("User", back_populates="emergency_contacts")


class TherapistProfile(Base):
    __tablename__ = "therapist_profiles"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)
    qualifications = Column(String(300), default="", nullable=False)
    specializations = Column(JSON, default=list, nullable=False)
    professional_description = Column(Text, default="", nullable=False)
    license_number = Column(String(100), nullable=True)
    verification_status = Column(
        String(30), default="pending_verification", nullable=False
    )  # pending_verification | verified | rejected
    availability = Column(String(300), nullable=True)
    professional_phone_country_code = Column(String(10), nullable=True)
    professional_phone_number = Column(String(25), nullable=True)
    share_contact_number = Column(Boolean, default=False, nullable=False)
    is_accepting_patients = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    user = relationship("User", back_populates="therapist_profile")


class TherapistConnection(Base):
    __tablename__ = "therapist_connections"
    __table_args__ = (
        UniqueConstraint("patient_id", "therapist_id", name="uq_patient_therapist"),
    )

    id = Column(Integer, primary_key=True, index=True)
    patient_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    therapist_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    status = Column(String(20), default="pending", index=True, nullable=False)  # pending | accepted | rejected
    request_note = Column(Text, nullable=True)
    response_note = Column(Text, nullable=True)
    share_assessments = Column(Boolean, default=False, nullable=False)
    share_mood_summary = Column(Boolean, default=False, nullable=False)
    share_full_report = Column(Boolean, default=False, nullable=False)
    consent_updated_at = Column(DateTime(timezone=True), nullable=True)
    requested_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    responded_at = Column(DateTime(timezone=True), nullable=True)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    patient = relationship("User", foreign_keys=[patient_id])
    therapist = relationship("User", foreign_keys=[therapist_id])
    messages = relationship(
        "TherapistMessage",
        back_populates="connection",
        cascade="all, delete-orphan",
        order_by="TherapistMessage.created_at",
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
    is_read = Column(Boolean, default=False, index=True, nullable=False)
    read_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, index=True, nullable=False)

    connection = relationship("TherapistConnection", back_populates="messages")
    sender = relationship("User", foreign_keys=[sender_id])
    recipient = relationship("User", foreign_keys=[recipient_id])


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True, index=True)
    actor_user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), index=True, nullable=True)
    target_user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), index=True, nullable=True)
    action = Column(String(80), index=True, nullable=False)
    resource_type = Column(String(50), nullable=False)
    resource_id = Column(Integer, nullable=True)
    details = Column(JSON, default=dict, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, index=True, nullable=False)


Index("ix_therapist_msg_conn_created", TherapistMessage.connection_id, TherapistMessage.created_at)
Index("ix_therapist_msg_recipient_read", TherapistMessage.recipient_id, TherapistMessage.is_read)


class AppointmentSlot(Base):
    __tablename__ = "appointment_slots"
    __table_args__ = (
        UniqueConstraint("therapist_id", "slot_date", "start_time", name="uq_therapist_slot_start"),
    )

    id = Column(Integer, primary_key=True, index=True)
    therapist_id = Column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    slot_date = Column(Date, index=True, nullable=False)
    start_time = Column(String(5), nullable=False)  # HH:MM (24h)
    end_time = Column(String(5), nullable=False)    # HH:MM (24h)
    session_mode = Column(String(30), default="video", nullable=False)  # video | audio | in_person
    notes = Column(String(300), nullable=True)
    status = Column(
        String(20), default="available", index=True, nullable=False
    )  # available | booked | blocked
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    therapist = relationship("User", foreign_keys=[therapist_id])
    appointments = relationship("Appointment", back_populates="slot")


class Appointment(Base):
    __tablename__ = "appointments"

    id = Column(Integer, primary_key=True, index=True)
    booking_reference = Column(String(32), unique=True, index=True, nullable=False)
    patient_id = Column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    therapist_id = Column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    slot_id = Column(
        Integer, ForeignKey("appointment_slots.id", ondelete="SET NULL"), index=True, nullable=True
    )
    appointment_date = Column(Date, index=True, nullable=False)
    start_time = Column(String(5), nullable=False)
    end_time = Column(String(5), nullable=False)
    session_mode = Column(String(30), default="video", nullable=False)
    status = Column(
        String(20), default="booked", index=True, nullable=False
    )  # booked | cancelled | completed
    reason = Column(Text, nullable=True)
    cancellation_reason = Column(Text, nullable=True)
    cancelled_by_role = Column(String(20), nullable=True)
    cancelled_at = Column(DateTime(timezone=True), nullable=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)
    booked_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    patient = relationship("User", foreign_keys=[patient_id])
    therapist = relationship("User", foreign_keys=[therapist_id])
    slot = relationship("AppointmentSlot", foreign_keys=[slot_id], back_populates="appointments")


Index("ix_slot_therapist_date_status", AppointmentSlot.therapist_id, AppointmentSlot.slot_date, AppointmentSlot.status)
Index("ix_appointment_patient_date", Appointment.patient_id, Appointment.appointment_date)
Index("ix_appointment_therapist_date", Appointment.therapist_id, Appointment.appointment_date)
Index(
    "uq_active_appointment_slot",
    Appointment.slot_id,
    unique=True,
    sqlite_where=text("status = 'booked' AND slot_id IS NOT NULL"),
    postgresql_where=text("status = 'booked' AND slot_id IS NOT NULL"),
)


class PatientMentalHealthReport(Base):
    __tablename__ = "patient_mental_health_reports"
    __table_args__ = (
        UniqueConstraint("patient_id", "version", name="uq_patient_report_version"),
    )

    id = Column(Integer, primary_key=True, index=True)
    patient_id = Column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    report_code = Column(String(32), unique=True, index=True, nullable=False)
    version = Column(Integer, default=1, nullable=False)
    trigger_source = Column(String(50), default="auto", nullable=False)
    data_signature = Column(String(64), nullable=False)
    report_data = Column(JSON, default=dict, nullable=False)
    pdf_storage_path = Column(String(500), nullable=True)
    pdf_size_bytes = Column(Integer, default=0, nullable=False)
    generated_at = Column(DateTime(timezone=True), default=utcnow, index=True, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    patient = relationship("User", foreign_keys=[patient_id])
    access_logs = relationship(
        "ReportAccessLog",
        back_populates="report",
        cascade="all, delete-orphan",
    )


class ReportAccessLog(Base):
    __tablename__ = "report_access_logs"

    id = Column(Integer, primary_key=True, index=True)
    report_id = Column(
        Integer,
        ForeignKey("patient_mental_health_reports.id", ondelete="CASCADE"),
        index=True,
        nullable=True,
    )
    patient_id = Column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    accessor_user_id = Column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), index=True, nullable=True
    )
    accessor_role = Column(String(20), nullable=False)
    access_type = Column(String(40), index=True, nullable=False)  # view | download_pdf | denied
    authorized = Column(Boolean, default=True, nullable=False)
    details = Column(JSON, default=dict, nullable=False)
    accessed_at = Column(DateTime(timezone=True), default=utcnow, index=True, nullable=False)

    report = relationship("PatientMentalHealthReport", back_populates="access_logs")


Index("ix_report_patient_generated", PatientMentalHealthReport.patient_id, PatientMentalHealthReport.generated_at)
Index("ix_report_access_patient_time", ReportAccessLog.patient_id, ReportAccessLog.accessed_at)
