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
    MessageResponse,
    RAGSource,
    RecommendationItem,
    SafetyInfo,
)
from app.services.ai_service import ai_service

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
