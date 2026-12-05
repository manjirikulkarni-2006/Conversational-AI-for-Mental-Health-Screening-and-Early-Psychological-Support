import logging
import re
from typing import Any, Dict, List, Optional, Tuple

import httpx
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.database.models import UserVideoInteraction, VideoResource
from app.services.memory_service import extract_concerns

logger = logging.getLogger(__name__)

VIDEO_CATEGORIES = [
    {"id": "academic_stress", "label": "Academic Stress & Anxiety"},
    {"id": "cbt", "label": "CBT & Cognitive Restructuring"},
    {"id": "breathing_relaxation", "label": "Breathing & Relaxation"},
    {"id": "mindfulness_grounding", "label": "Mindfulness & Grounding"},
    {"id": "sleep_hygiene", "label": "Sleep Hygiene"},
    {"id": "emotional_regulation", "label": "Emotional Regulation & Coping"},
]

# Genuinely verified YouTube educational & self-help videos across all 6 topics
CURATED_VIDEOS: List[Dict[str, Any]] = [
    {
        "youtube_id": "8vfLmShk7MM",
        "title": "Escaping the Anxiety/Burnout/Depression Cycle",
        "channel_name": "Therapy in a Nutshell",
        "description": "Learn how to break the anxiety-burnout-depression cycle by adopting sustainable pacing and healthier coping strategies.",
        "category": "academic_stress",
        "duration_seconds": 529,
        "duration_label": "8:49",
        "tags": ["academic", "burnout", "stress", "overwhelm", "study", "cycle"],
    },
    {
        "youtube_id": "-RZ86OB9hw4",
        "title": "Conquering exam stress: lessons from our bodies",
        "channel_name": "The Physiological Society",
        "description": "Understand the body's stress response during exams and practical evidence-based ways to regulate pre-test tension.",
        "category": "academic_stress",
        "duration_seconds": 152,
        "duration_label": "2:32",
        "tags": ["exam", "academic", "stress", "students", "test anxiety"],
    },
    {
        "youtube_id": "aAVGyRMS3gE",
        "title": "Cognitive Distortions: Cognitive Behavioral Therapy Techniques 18/30",
        "channel_name": "Therapy in a Nutshell",
        "description": "Licensed therapist Emma McAdam explains common cognitive distortions and how CBT thought reframing reduces distress.",
        "category": "cbt",
        "duration_seconds": 1043,
        "duration_label": "17:23",
        "tags": ["cbt", "cognitive distortions", "negative thoughts", "reframing", "overthinking"],
    },
    {
        "youtube_id": "5zuv4DD0BO4",
        "title": "How to Change How You Think: Cognitive Distortions Part 2",
        "channel_name": "Therapy in a Nutshell",
        "description": "Practical cognitive restructuring steps to notice unhelpful thought traps and build balanced, realistic perspectives.",
        "category": "cbt",
        "duration_seconds": 815,
        "duration_label": "13:35",
        "tags": ["cbt", "cognitive restructuring", "self-critical", "thoughts"],
    },
    {
        "youtube_id": "Rt08wzTYKHg",
        "title": "4-4-4-4 Breathing Exercise | Box Breathing for Calm and Focus",
        "channel_name": "Pocket Breath Coach - Luke Horton",
        "description": "Guided 4-4-4-4 box breathing practice to slow your heart rate, settle acute anxiety, and restore calm focus.",
        "category": "breathing_relaxation",
        "duration_seconds": 305,
        "duration_label": "5:05",
        "tags": ["breathing", "box breathing", "panic", "calm", "relaxation"],
    },
    {
        "youtube_id": "FDikCuovqxk",
        "title": "10 Minutes Box Breathing Relaxation Exercise | Beginner Pace",
        "channel_name": "Hands-On Meditation",
        "description": "A gentle 10-minute beginner-paced guided breathing exercise designed to release physical tension and ease anxiety.",
        "category": "breathing_relaxation",
        "duration_seconds": 717,
        "duration_label": "11:57",
        "tags": ["breathing", "relaxation", "guided", "anxiety relief"],
    },
    {
        "youtube_id": "30VMIEmA114",
        "title": "The 5-4-3-2-1 Method: A Grounding Exercise to Manage Anxiety",
        "channel_name": "The Partnership In Education",
        "description": "Step-by-step walkthrough of the 5-4-3-2-1 sensory grounding technique to anchor yourself in the present moment.",
        "category": "mindfulness_grounding",
        "duration_seconds": 268,
        "duration_label": "4:28",
        "tags": ["grounding", "5-4-3-2-1", "mindfulness", "panic", "present"],
    },
    {
        "youtube_id": "d-tleAETX2Y",
        "title": "The 5-4-3-2-1 Grounding Technique for Anxiety Relief",
        "channel_name": "Dr. Tracey Marks",
        "description": "Psychiatrist Dr. Tracey Marks demonstrates how the 5-4-3-2-1 sensory method interrupts spiraling anxiety quickly.",
        "category": "mindfulness_grounding",
        "duration_seconds": 56,
        "duration_label": "0:56",
        "tags": ["grounding", "mindfulness", "anxiety", "quick reset"],
    },
    {
        "youtube_id": "fk-_SwHhLLc",
        "title": "Sleep Hygiene: Train Your Brain to Fall Asleep and Sleep Better",
        "channel_name": "Therapy in a Nutshell",
        "description": "Evidence-informed sleep hygiene habits to quiet a racing mind at bedtime and strengthen circadian sleep consistency.",
        "category": "sleep_hygiene",
        "duration_seconds": 461,
        "duration_label": "7:41",
        "tags": ["sleep", "insomnia", "sleep hygiene", "bedtime", "rest"],
    },
    {
        "youtube_id": "lPaIMwaiANI",
        "title": "Insomnia - with Sleep Expert Martin Reed",
        "channel_name": "Therapy in a Nutshell",
        "description": "In-depth discussion on CBT-I principles, letting go of sleep struggle, and rebuilding natural sleep confidence.",
        "category": "sleep_hygiene",
        "duration_seconds": 2432,
        "duration_label": "40:32",
        "tags": ["insomnia", "cbt-i", "sleep", "awake", "tired"],
    },
    {
        "youtube_id": "vXAr5dh23zU",
        "title": "How to Process Your Emotions: Course Introduction",
        "channel_name": "Therapy in a Nutshell",
        "description": "Learn healthy emotional regulation skills and why processing feelings rather than suppressing them builds resilience.",
        "category": "emotional_regulation",
        "duration_seconds": 901,
        "duration_label": "15:01",
        "tags": ["emotions", "emotional regulation", "coping", "feelings", "sad"],
    },
    {
        "youtube_id": "AyP4wujnb0g",
        "title": "4 Essential Habits for Emotional Regulation",
        "channel_name": "Therapy in a Nutshell",
        "description": "Four practical daily habits for emotional regulation, distress tolerance, and healthy mental well-being coping.",
        "category": "emotional_regulation",
        "duration_seconds": 1072,
        "duration_label": "17:52",
        "tags": ["emotional regulation", "habits", "coping", "resilience"],
    },
]


def _parse_iso8601_duration(iso_dur: str) -> Tuple[Optional[int], str]:
    match = re.match(r"^PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?$", iso_dur or "")
    if not match:
        return None, ""
    hours = int(match.group(1) or 0)
    minutes = int(match.group(2) or 0)
    seconds = int(match.group(3) or 0)
    total = hours * 3600 + minutes * 60 + seconds
    if hours > 0:
        label = f"{hours}:{minutes:02d}:{seconds:02d}"
    else:
        label = f"{minutes}:{seconds:02d}"
    return total, label


def ensure_curated_videos_seeded(db: Session) -> None:
    existing_ids = {
        row[0] for row in db.query(VideoResource.youtube_id).all()
    }
    added = False
    for item in CURATED_VIDEOS:
        if item["youtube_id"] in existing_ids:
            continue
        vid = item["youtube_id"]
        db.add(
            VideoResource(
                youtube_id=vid,
                title=item["title"],
                channel_name=item["channel_name"],
                description=item["description"],
                category=item["category"],
                duration_seconds=item["duration_seconds"],
                duration_label=item["duration_label"],
                thumbnail_url=f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg",
                watch_url=f"https://www.youtube.com/watch?v={vid}",
                embed_url=f"https://www.youtube.com/embed/{vid}",
                source_type="curated",
                tags=item["tags"],
            )
        )
        added = True
    if added:
        db.commit()


async def search_youtube_api(
    db: Session,
    query: str,
    category: str = "emotional_regulation",
    max_results: int = 4,
) -> Tuple[List[VideoResource], Optional[str]]:
    """
    Search YouTube Data API v3 when YOUTUBE_API_KEY is configured in backend environment.
    Returns (list_of_VideoResource, notice_or_error).
    """
    settings = get_settings()
    if not settings.YOUTUBE_SEARCH_ENABLED or not settings.YOUTUBE_API_KEY.strip():
        return [], "YouTube Data API key is not configured; using verified curated library."

    api_key = settings.YOUTUBE_API_KEY.strip()
    search_url = "https://www.googleapis.com/youtube/v3/search"
    videos_url = "https://www.googleapis.com/youtube/v3/videos"

    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            search_resp = await client.get(
                search_url,
                params={
                    "part": "snippet",
                    "q": f"{query} mental health self help",
                    "type": "video",
                    "videoEmbeddable": "true",
                    "safeSearch": "strict",
                    "maxResults": max_results,
                    "key": api_key,
                },
            )
            search_resp.raise_for_status()
            search_data = search_resp.json()
            video_ids = [
                it.get("id", {}).get("videoId")
                for it in search_data.get("items", [])
                if it.get("id", {}).get("videoId")
            ]
            if not video_ids:
                return [], "YouTube API returned no matching embeddable videos."

            details_resp = await client.get(
                videos_url,
                params={
                    "part": "snippet,contentDetails",
                    "id": ",".join(video_ids),
                    "key": api_key,
                },
            )
            details_resp.raise_for_status()
            details_data = details_resp.json()

        results: List[VideoResource] = []
        for item in details_data.get("items", []):
            vid = item.get("id")
            if not vid:
                continue
            snippet = item.get("snippet", {})
            content = item.get("contentDetails", {})
            dur_sec, dur_label = _parse_iso8601_duration(content.get("duration", ""))
            thumbs = snippet.get("thumbnails", {})
            thumb_url = (
                thumbs.get("high", {}).get("url")
                or thumbs.get("medium", {}).get("url")
                or f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg"
            )

            existing = (
                db.query(VideoResource).filter(VideoResource.youtube_id == vid).first()
            )
            if existing is None:
                existing = VideoResource(
                    youtube_id=vid,
                    title=snippet.get("title", "Mental Well-Being Video")[:300],
                    channel_name=snippet.get("channelTitle", "YouTube")[:150],
                    description=(snippet.get("description", "") or "")[:600],
                    category=category or "emotional_regulation",
                    duration_seconds=dur_sec,
                    duration_label=dur_label,
                    thumbnail_url=thumb_url,
                    watch_url=f"https://www.youtube.com/watch?v={vid}",
                    embed_url=f"https://www.youtube.com/embed/{vid}",
                    source_type="youtube_api",
                    tags=[w.lower() for w in query.split() if len(w) > 2][:6],
                )
                db.add(existing)
                db.flush()
            results.append(existing)
        db.commit()
        return results, None
    except Exception as exc:
        logger.warning("YouTube API search failed, falling back to curated library: %s", exc)
        return [], f"YouTube Data API unavailable ({exc}); showing verified curated videos."


def _detect_video_categories(text: str, user_context: Dict[str, Any]) -> List[Tuple[str, str]]:
    """Map user message and consented context to prioritized (category, reason) pairs."""
    lower = (text or "").lower()
    concerns = extract_concerns([text])
    scored: List[Tuple[int, str, str]] = []

    if any(w in lower for w in ["exam", "study", "academic", "college", "university", "assignment", "grade", "school", "deadline"]):
        scored.append((10, "academic_stress", "Tailored for managing academic pressure, study burnout, and exam anxiety."))
    if any(w in lower for w in ["sleep", "insomnia", "bedtime", "awake", "night", "tired", "rest"]) or "sleep" in concerns:
        scored.append((9, "sleep_hygiene", "Supports calming a racing mind at bedtime and improving sleep hygiene."))
    if any(w in lower for w in ["breath", "breathing", "panic", "heart racing", "tense", "calm down", "relax"]):
        scored.append((9, "breathing_relaxation", "A guided breathing exercise to settle physical anxiety and tension."))
    if any(w in lower for w in ["ground", "grounding", "mindful", "mindfulness", "present", "spiral", "overwhelmed"]):
        scored.append((8, "mindfulness_grounding", "Helps anchor your attention in the present moment using sensory grounding."))
    if any(w in lower for w in ["thought", "negative", "cbt", "overthinking", "cognitive", "failure", "self-critical", "worry"]):
        scored.append((8, "cbt", "Explains CBT thought reframing to challenge unhelpful thinking patterns."))
    if any(w in lower for w in ["emotion", "cry", "sad", "feelings", "cope", "coping", "low", "stressed"]) or "low mood" in concerns or "stress" in concerns or "anxiety" in concerns:
        scored.append((7, "emotional_regulation", "Practical emotional regulation skills for processing difficult feelings."))

    # Check consented user context for additional relevance
    if not scored:
        for mood in user_context.get("recent_moods", []):
            lbl = (mood.get("mood_label") or "").lower()
            if lbl in ("anxious", "stressed", "overwhelmed"):
                scored.append((5, "breathing_relaxation", "Recommended based on your recent mood check-ins."))
                break
            if lbl in ("sad", "tired"):
                scored.append((5, "emotional_regulation", "Recommended to support gentle emotional coping."))
                break

    scored.sort(key=lambda item: item[0], reverse=True)
    seen = set()
    ordered: List[Tuple[str, str]] = []
    for _, cat, reason in scored:
        if cat not in seen:
            seen.add(cat)
            ordered.append((cat, reason))
    return ordered


async def recommend_videos_for_chat(
    db: Session,
    user_id: int,
    message_text: str,
    user_context: Dict[str, Any],
    recent_assistant_messages: List[str],
    limit: int = 2,
) -> List[Dict[str, Any]]:
    """
    Recommend 1-2 relevant self-help videos based on conversation context and user preferences.
    Never runs when crisis safety mode is active.
    """
    ensure_curated_videos_seeded(db)
    categories = _detect_video_categories(message_text, user_context)
    if not categories:
        return []

    # Respect user preferences: exclude videos marked 'not_helpful'
    interactions = (
        db.query(UserVideoInteraction)
        .filter(UserVideoInteraction.user_id == user_id)
        .all()
    )
    excluded_ids = {i.video_id for i in interactions if i.feedback == "not_helpful"}
    helpful_ids = {i.video_id for i in interactions if i.feedback == "helpful"}
    watched_ids = {i.video_id for i in interactions if i.watch_count > 0}

    recent_joined = " ".join(recent_assistant_messages).lower()
    picks: List[Dict[str, Any]] = []
    seen_video_ids = set()

    # Try YouTube Data API first if configured and top category matches specific user query
    settings = get_settings()
    if settings.YOUTUBE_SEARCH_ENABLED and settings.YOUTUBE_API_KEY.strip():
        top_cat, top_reason = categories[0]
        api_videos, _ = await search_youtube_api(db, message_text[:100], category=top_cat, max_results=2)
        for v in api_videos:
            if v.id in excluded_ids or v.id in seen_video_ids:
                continue
            seen_video_ids.add(v.id)
            picks.append(
                {
                    "type": "video",
                    "id": v.youtube_id,
                    "video_db_id": v.id,
                    "youtube_id": v.youtube_id,
                    "title": v.title,
                    "channel_name": v.channel_name,
                    "description": v.description,
                    "category": v.category,
                    "duration_label": v.duration_label,
                    "thumbnail_url": v.thumbnail_url,
                    "watch_url": v.watch_url,
                    "embed_url": v.embed_url,
                    "reason": top_reason,
                }
            )
            if len(picks) >= limit:
                return picks

    # Curated verified video selection
    for cat, reason in categories:
        candidates = (
            db.query(VideoResource)
            .filter(VideoResource.category == cat)
            .all()
        )
        # Prefer unwatched or helpful videos, skip not_helpful
        candidates = [v for v in candidates if v.id not in excluded_ids and v.id not in seen_video_ids]
        candidates.sort(
            key=lambda v: (
                0 if v.id not in watched_ids else 1,
                0 if v.id in helpful_ids else 1,
                v.id,
            )
        )
        for v in candidates:
            if v.title.lower() in recent_joined:
                continue
            seen_video_ids.add(v.id)
            picks.append(
                {
                    "type": "video",
                    "id": v.youtube_id,
                    "video_db_id": v.id,
                    "youtube_id": v.youtube_id,
                    "title": v.title,
                    "channel_name": v.channel_name,
                    "description": v.description,
                    "category": v.category,
                    "duration_label": v.duration_label,
                    "thumbnail_url": v.thumbnail_url,
                    "watch_url": v.watch_url,
                    "embed_url": v.embed_url,
                    "reason": reason,
                }
            )
            break
        if len(picks) >= limit:
            break

    return picks[:limit]
