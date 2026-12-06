import logging
import re
from typing import Any, Dict, List, Optional, Tuple

import httpx
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.database.models import Conversation, Message, User, UserPreference
from app.services.exercise_catalog import EXERCISE_CATALOG
from app.services.memory_service import (
    build_authorized_user_context,
    extract_concerns,
    maybe_update_conversation_memory,
)
from app.services.rag_service import RetrievedChunk, rag_service
from app.services.safety_service import SafetyResult, safety_service

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """You are MindCare AI, a compassionate, calm, evidence-informed mental well-being support companion.

Core boundaries and behavior:
1. You are NOT a doctor, therapist, or diagnostic system. Never diagnose a mental disorder or prescribe medication.
2. Listen warmly and respond empathetically to the user's actual message before offering practical suggestions.
3. Ask at most ONE thoughtful, natural follow-up question that moves the conversation forward without repeating questions already answered in the conversation history.
4. Ground psychoeducational advice in the provided Retrieved Knowledge Context when relevant. Do not invent citations, statistics, or medical claims.
5. If you do not have enough information or the question falls outside reliable mental well-being support (for example, specific medical diagnosis, medication dosing, or unrelated specialized topics), openly state that limitation and suggest consulting a qualified professional.
6. Keep responses clear, well-structured, concise (typically 2-4 short paragraphs or bullet points), and genuinely human-centered.
7. Never contradict crisis or safety instructions.
"""


def _recommend_tools(
    user_text: str,
    user_context: Dict[str, Any],
    recent_assistant_messages: List[str],
) -> List[Dict[str, Any]]:
    """
    Generate contextual CBT exercise or screening recommendations based on user concerns
    and recent records, avoiding repetitive recommendations.
    """
    concerns = extract_concerns([user_text])
    lower_text = user_text.lower()
    recommendations: List[Dict[str, Any]] = []

    recent_text = " ".join(recent_assistant_messages).lower()

    # Exercise suggestions
    if "anxiety" in concerns or any(w in lower_text for w in ["panic", "racing heart", "tense", "calm down"]):
        ex = next((e for e in EXERCISE_CATALOG if e["id"] == "breathing-box-4444"), None)
        if ex:
            recommendations.append(
                {
                    "type": "exercise",
                    "id": ex["id"],
                    "title": ex["title"],
                    "category": ex["category"],
                    "reason": "Helpful for slowing down physical anxiety and grounding in the present moment.",
                }
            )
    if any(w in lower_text for w in ["negative thought", "failure", "overthinking", "worthless", "self-critical"]) or "stress" in concerns:
        ex = next((e for e in EXERCISE_CATALOG if e["id"] == "thought-record-standard"), None)
        if ex:
            recommendations.append(
                {
                    "type": "exercise",
                    "id": ex["id"],
                    "title": ex["title"],
                    "category": ex["category"],
                    "reason": "Helps examine distressing automatic thoughts and build a balanced perspective.",
                }
            )
    if "low mood" in concerns or any(w in lower_text for w in ["unmotivated", "no energy", "stuck", "procrastinating"]):
        ex = next((e for e in EXERCISE_CATALOG if e["id"] == "behavioral-activation-planner"), None)
        if ex:
            recommendations.append(
                {
                    "type": "exercise",
                    "id": ex["id"],
                    "title": ex["title"],
                    "category": ex["category"],
                    "reason": "Supports taking one small, manageable step when motivation feels low.",
                }
            )

    if not recommendations and any(w in lower_text for w in ["journal", "reflect", "confused", "feelings", "day"]):
        ex = next((e for e in EXERCISE_CATALOG if e["id"] == "mood-journaling-guided"), None)
        if ex:
            recommendations.append(
                {
                    "type": "exercise",
                    "id": ex["id"],
                    "title": ex["title"],
                    "category": ex["category"],
                    "reason": "A gentle space to untangle feelings and notice possible triggers.",
                }
            )

    # Contextual screening invitations (avoid repeating if recently suggested)
    recent_assessments = user_context.get("recent_assessments", [])
    has_recent_phq9 = any(a.get("type") == "PHQ-9" for a in recent_assessments)
    has_recent_gad7 = any(a.get("type") == "GAD-7" for a in recent_assessments)

    if ("low mood" in concerns or "sleep" in concerns) and not has_recent_phq9 and "phq-9" not in recent_text:
        recommendations.append(
            {
                "type": "assessment",
                "id": "PHQ-9",
                "title": "PHQ-9 Well-Being Screening",
                "category": "screening",
                "reason": "A brief 9-question check-in to reflect on low mood, sleep, and energy over the past 2 weeks (not a diagnosis).",
            }
        )
    elif "anxiety" in concerns and not has_recent_gad7 and "gad-7" not in recent_text:
        recommendations.append(
            {
                "type": "assessment",
                "id": "GAD-7",
                "title": "GAD-7 Anxiety Screening",
                "category": "screening",
                "reason": "A brief 7-question check-in to explore worry and tension patterns over the past 2 weeks (not a diagnosis).",
            }
        )

    return recommendations[:2]


def _format_user_context_block(user: User, user_context: Dict[str, Any]) -> str:
    lines = [f"User first name: {user.full_name.split()[0]}"]

    memories = user_context.get("memories") or []
    if memories:
        lines.append("Consent-approved conversation memories:")
        for m in memories[:3]:
            lines.append(f"- {m['summary']}")

    moods = user_context.get("recent_moods") or []
    if moods:
        mood_str = "; ".join(
            f"{m['recorded_at']}: {m['mood_label']} ({m['mood_score']}/10)"
            for m in moods
        )
        lines.append(f"Recent recorded moods: {mood_str}")

    assessments = user_context.get("recent_assessments") or []
    if assessments:
        assess_str = "; ".join(
            f"{a['type']} score {a['total_score']} ({a['severity']}) on {a['completed_at']}"
            for a in assessments[:2]
        )
        lines.append(f"Recent screening results: {assess_str}")

    exercises = user_context.get("recent_exercises") or []
    if exercises:
        ex_str = "; ".join(f"{e['title']} ({e['status']})" for e in exercises)
        lines.append(f"Recent CBT exercises: {ex_str}")

    return "\n".join(lines)


class AIService:
    """Central conversational AI orchestrator for MindCare AI."""

    async def check_ollama_health(self) -> Dict[str, Any]:
        settings = get_settings()
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                resp = await client.get(f"{settings.OLLAMA_BASE_URL.rstrip('/')}/api/tags")
                resp.raise_for_status()
                data = resp.json()
                models = [m.get("name") for m in data.get("models", [])]
                return {
                    "available": True,
                    "configured_model": settings.OLLAMA_MODEL,
                    "installed_models": models,
                    "error": None,
                }
        except Exception as exc:
            return {
                "available": False,
                "configured_model": settings.OLLAMA_MODEL,
                "installed_models": [],
                "error": str(exc),
            }

    async def _call_ollama(self, messages: List[Dict[str, str]]) -> Tuple[Optional[str], Optional[str]]:
        settings = get_settings()
        url = f"{settings.OLLAMA_BASE_URL.rstrip('/')}/api/chat"
        payload = {
            "model": settings.OLLAMA_MODEL,
            "messages": messages,
            "stream": False,
            "options": {
                "temperature": settings.OLLAMA_TEMPERATURE,
                "num_ctx": settings.OLLAMA_NUM_CTX,
                "num_predict": settings.OLLAMA_NUM_PREDICT,
            },
        }
        try:
            async with httpx.AsyncClient(timeout=float(settings.OLLAMA_TIMEOUT_SECONDS)) as client:
                resp = await client.post(url, json=payload)
                resp.raise_for_status()
                data = resp.json()
                content = (data.get("message") or {}).get("content", "").strip()
                if not content:
                    return None, "Ollama returned an empty response."
                return content, None
        except httpx.ConnectError:
            return (
                None,
                f"Cannot connect to Ollama at {settings.OLLAMA_BASE_URL}. Please ensure Ollama is running (`ollama serve`) and model `{settings.OLLAMA_MODEL}` is pulled.",
            )
        except httpx.HTTPStatusError as exc:
            detail = exc.response.text[:300] if exc.response is not None else str(exc)
            return None, f"Ollama returned HTTP {exc.response.status_code}: {detail}"
        except httpx.TimeoutException:
            return None, "The AI model timed out while generating a response. Please retry."
        except Exception as exc:
            return None, f"Unexpected LLM service error: {exc}"

    async def process_chat_turn(
        self,
        db: Session,
        user: User,
        message_text: str,
        conversation_id: Optional[int] = None,
    ) -> Dict[str, Any]:
        """
        Execute the full 10-step orchestration pipeline for a user message.
        """
        settings = get_settings()
        cleaned_text = message_text.strip()

        # 1. Resolve or create user-owned conversation
        conversation: Optional[Conversation] = None
        if conversation_id is not None:
            conversation = (
                db.query(Conversation)
                .filter(
                    Conversation.id == conversation_id,
                    Conversation.user_id == user.id,
                )
                .first()
            )
            if conversation is None:
                raise ValueError("Conversation not found.")
        else:
            title_preview = re.sub(r"\s+", " ", cleaned_text)[:60]
            if len(cleaned_text) > 60:
                title_preview += "..."
            conversation = Conversation(
                user_id=user.id,
                title=title_preview or "Support Conversation",
            )
            db.add(conversation)
            db.commit()
            db.refresh(conversation)

        # Persist incoming user message
        user_msg = Message(
            conversation_id=conversation.id,
            user_id=user.id,
            role="user",
            content=cleaned_text,
        )
        db.add(user_msg)
        db.commit()
        db.refresh(user_msg)

        # 2. SAFETY FIRST (before RAG and LLM)
        last_safety_msg = (
            db.query(Message)
            .filter(
                Message.conversation_id == conversation.id,
                Message.user_id == user.id,
                Message.is_safety_triggered.is_(True),
            )
            .order_by(Message.created_at.desc(), Message.id.desc())
            .first()
        )
        prior_safety_active = last_safety_msg is not None
        prior_checkin_status = (
            (last_safety_msg.safety_metadata or {}).get("checkin_status")
            if last_safety_msg is not None
            else None
        )

        safety_result: SafetyResult = safety_service.evaluate_message(
            cleaned_text,
            safety_mode_active=prior_safety_active,
            checkin_status=prior_checkin_status,
        )
        if safety_result.triggered:
            safety_msg = Message(
                conversation_id=conversation.id,
                user_id=user.id,
                role="safety",
                content=safety_result.response_text or "",
                is_safety_triggered=True,
                safety_level=safety_result.level,
                safety_metadata=safety_result.to_dict(),
                sources=[],
                recommendations=[],
                model_used="safety-orchestrator",
            )
            db.add(safety_msg)
            db.commit()
            db.refresh(safety_msg)
            return {
                "conversation": conversation,
                "user_message": user_msg,
                "assistant_message": safety_msg,
                "safety": safety_result.to_dict(),
                "sources": [],
                "recommendations": [],
                "llm_error": None,
            }

        # 3 & 4 & 5. Retrieve authorized user context + conversation history
        user_context = build_authorized_user_context(db, user.id)
        prefs = db.query(UserPreference).filter(UserPreference.user_id == user.id).first()
        show_rag_sources = prefs.show_rag_sources if prefs else True

        history_rows = (
            db.query(Message)
            .filter(
                Message.conversation_id == conversation.id,
                Message.id != user_msg.id,
            )
            .order_by(Message.created_at.desc())
            .limit(10)
            .all()
        )
        history_rows.reverse()

        # 6. RAG semantic retrieval
        retrieved_chunks: List[RetrievedChunk] = rag_service.retrieve(cleaned_text)
        rag_context_text = rag_service.format_context_for_prompt(retrieved_chunks)
        formatted_sources = (
            rag_service.format_sources_for_response(retrieved_chunks)
            if show_rag_sources
            else []
        )

        # 7. Assemble Ollama messages
        context_block = _format_user_context_block(user, user_context)
        system_sections = [SYSTEM_PROMPT, f"Authenticated User Context:\n{context_block}"]
        if rag_context_text:
            system_sections.append(
                "Retrieved Evidence-Informed Knowledge Context (use accurately when helpful; do not fabricate extra sources):\n"
                + rag_context_text
            )
        else:
            system_sections.append(
                "No specific knowledge-base passage cleared the relevance threshold for this query. "
                "Respond empathetically within safe psychoeducational boundaries, and acknowledge openly if specialized information is unavailable."
            )

        ollama_messages: List[Dict[str, str]] = [
            {"role": "system", "content": "\n\n".join(system_sections)}
        ]
        for h in history_rows:
            role = "assistant" if h.role in ("assistant", "safety") else "user"
            ollama_messages.append({"role": role, "content": h.content})
        ollama_messages.append({"role": "user", "content": cleaned_text})

        # 8. Generate LLM response via Ollama
        llm_reply, llm_error = await self._call_ollama(ollama_messages)

        if llm_error or not llm_reply:
            # Never fabricate a fake AI reply; report real dependency/service status transparently
            error_content = (
                "I could not generate a response right now because the configured AI language service "
                f"({settings.OLLAMA_MODEL} via Ollama) is currently unavailable.\n\n"
                f"Details: {llm_error}\n\n"
                "Please verify that Ollama is running locally (`ollama serve`) and the model is installed (`ollama pull llama3`), then click Retry."
            )
            assistant_msg = Message(
                conversation_id=conversation.id,
                user_id=user.id,
                role="assistant",
                content=error_content,
                is_safety_triggered=False,
                safety_level="none",
                safety_metadata=safety_result.to_dict(),
                sources=formatted_sources,
                recommendations=[],
                model_used=None,
            )
            db.add(assistant_msg)
            db.commit()
            db.refresh(assistant_msg)
            return {
                "conversation": conversation,
                "user_message": user_msg,
                "assistant_message": assistant_msg,
                "safety": safety_result.to_dict(),
                "sources": formatted_sources,
                "recommendations": [],
                "llm_error": llm_error,
            }

        # 9 & 10. Recommendations & persistence
        recent_assistant_texts = [h.content for h in history_rows if h.role == "assistant"]
        recommendations = _recommend_tools(cleaned_text, user_context, recent_assistant_texts)

        assistant_msg = Message(
            conversation_id=conversation.id,
            user_id=user.id,
            role="assistant",
            content=llm_reply,
            is_safety_triggered=False,
            safety_level="none",
            safety_metadata=safety_result.to_dict(),
            sources=formatted_sources,
            recommendations=recommendations,
            model_used=settings.OLLAMA_MODEL,
        )
        db.add(assistant_msg)
        db.commit()
        db.refresh(assistant_msg)

        # Update consent-gated memory summary
        maybe_update_conversation_memory(db, user.id, conversation.id)

        return {
            "conversation": conversation,
            "user_message": user_msg,
            "assistant_message": assistant_msg,
            "safety": safety_result.to_dict(),
            "sources": formatted_sources,
            "recommendations": recommendations,
            "llm_error": None,
        }


ai_service = AIService()
