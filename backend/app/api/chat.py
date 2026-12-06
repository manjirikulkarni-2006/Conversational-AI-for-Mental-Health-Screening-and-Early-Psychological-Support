from datetime import datetime, timezone
from typing import List

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.security import get_current_user
from app.database.database import get_db
from app.database.models import Conversation, Message, User
from app.schemas.chat import (
    ChatMessageRequest,
    ChatTurnResponse,
    ConversationDetailResponse,
    ConversationSummaryResponse,
    CrisisResource,
    MessageResponse,
    RAGSource,
    RecommendationItem,
    SafetyCheckinRequest,
    SafetyCheckinResponse,
    SafetyInfo,
)
from app.services.ai_service import ai_service
from app.services.audit_service import record_audit_log
from app.services.safety_service import safety_service

router = APIRouter(prefix="/chat", tags=["AI Support Chat"])


@router.post("/message", response_model=ChatTurnResponse)
async def send_chat_message(
    payload: ChatMessageRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        result = await ai_service.process_chat_turn(
            db=db,
            user=current_user,
            message_text=payload.message,
            conversation_id=payload.conversation_id,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc

    conversation = result["conversation"]
    safety_dict = result["safety"]
    sources = [RAGSource(**src) for src in result["sources"]]
    recs = [RecommendationItem(**rec) for rec in result["recommendations"]]

    return ChatTurnResponse(
        conversation_id=conversation.id,
        conversation_title=conversation.title,
        user_message=MessageResponse.model_validate(result["user_message"]),
        assistant_message=MessageResponse.model_validate(result["assistant_message"]),
        safety=SafetyInfo(**safety_dict),
        sources=sources,
        recommendations=recs,
        llm_error=result["llm_error"],
    )


@router.get("/conversations", response_model=List[ConversationSummaryResponse])
def list_conversations(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    conversations = (
        db.query(Conversation)
        .filter(Conversation.user_id == current_user.id)
        .order_by(Conversation.updated_at.desc())
        .all()
    )
    items: List[ConversationSummaryResponse] = []
    for conv in conversations:
        msg_count = (
            db.query(Message)
            .filter(Message.conversation_id == conv.id)
            .count()
        )
        last_msg = (
            db.query(Message)
            .filter(Message.conversation_id == conv.id)
            .order_by(Message.created_at.desc())
            .first()
        )
        preview = None
        if last_msg:
            preview = last_msg.content[:90] + ("..." if len(last_msg.content) > 90 else "")
        items.append(
            ConversationSummaryResponse(
                id=conv.id,
                title=conv.title,
                created_at=conv.created_at,
                updated_at=conv.updated_at,
                message_count=msg_count,
                last_message_preview=preview,
            )
        )
    return items


@router.get("/conversations/{conversation_id}", response_model=ConversationDetailResponse)
def get_conversation(
    conversation_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    conv = (
        db.query(Conversation)
        .filter(
            Conversation.id == conversation_id,
            Conversation.user_id == current_user.id,
        )
        .first()
    )
    if conv is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found.")

    messages = (
        db.query(Message)
        .filter(Message.conversation_id == conv.id, Message.user_id == current_user.id)
        .order_by(Message.created_at.asc())
        .all()
    )
    return ConversationDetailResponse(
        id=conv.id,
        title=conv.title,
        created_at=conv.created_at,
        updated_at=conv.updated_at,
        messages=[MessageResponse.model_validate(m) for m in messages],
    )


@router.post("/conversations/{conversation_id}/safety-checkin", response_model=SafetyCheckinResponse)
def submit_safety_checkin(
    conversation_id: int,
    payload: SafetyCheckinRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    conv = (
        db.query(Conversation)
        .filter(
            Conversation.id == conversation_id,
            Conversation.user_id == current_user.id,
        )
        .first()
    )
    if conv is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found.")

    query = db.query(Message).filter(
        Message.conversation_id == conv.id,
        Message.user_id == current_user.id,
        Message.is_safety_triggered.is_(True),
    )
    if payload.message_id is not None:
        safety_msg = query.filter(Message.id == payload.message_id).first()
    else:
        safety_msg = query.order_by(Message.created_at.desc(), Message.id.desc()).first()

    if safety_msg is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Safety support message not found in this conversation.",
        )

    checkin_info = safety_service.build_checkin_response(payload.checkin_status)
    responded_at = datetime.now(timezone.utc).isoformat()

    updated_meta = dict(safety_msg.safety_metadata or {})
    updated_meta.update(
        {
            "safety_mode_active": True,
            "checkin_status": checkin_info["checkin_status"],
            "checkin_label": checkin_info["checkin_label"],
            "checkin_status_label": checkin_info["status_label"],
            "checkin_guidance": checkin_info["guidance"],
            "checkin_responded_at": responded_at,
        }
    )
    safety_msg.safety_metadata = updated_meta
    conv.updated_at = datetime.now(timezone.utc)

    record_audit_log(
        db,
        actor_user_id=current_user.id,
        target_user_id=current_user.id,
        action="safety_checkin_submitted",
        resource_type="conversation",
        resource_id=conv.id,
        details={
            "message_id": safety_msg.id,
            "checkin_status": checkin_info["checkin_status"],
        },
    )

    db.commit()
    db.refresh(safety_msg)

    return SafetyCheckinResponse(
        conversation_id=conv.id,
        message=MessageResponse.model_validate(safety_msg),
        checkin_status=checkin_info["checkin_status"],
        checkin_label=checkin_info["checkin_label"],
        status_label=checkin_info["status_label"],
        guidance=checkin_info["guidance"],
        safety_mode_active=True,
        resources=[CrisisResource(**r) for r in checkin_info["resources"]],
    )


@router.delete("/conversations/{conversation_id}")
def delete_conversation(
    conversation_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    conv = (
        db.query(Conversation)
        .filter(
            Conversation.id == conversation_id,
            Conversation.user_id == current_user.id,
        )
        .first()
    )
    if conv is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found.")

    db.delete(conv)
    db.commit()
    return {"message": "Conversation deleted.", "conversation_id": conversation_id}
