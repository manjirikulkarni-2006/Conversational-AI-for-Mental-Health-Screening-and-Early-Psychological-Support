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
