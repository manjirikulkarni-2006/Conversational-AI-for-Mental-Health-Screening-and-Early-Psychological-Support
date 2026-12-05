from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import (
    assessments,
    audio,
    auth,
    chat,
    dashboard,
    emergency_contacts,
    exercises,
    memory,
    mood,
    progress,
    reports,
    therapists,
    users,
    videos,
)
from app.core.config import get_settings
from app.database.database import init_db
from app.services.ai_service import ai_service
from app.services.rag_service import rag_service

settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


app = FastAPI(
    title=settings.APP_NAME,
    description="MindCare AI – Conversational AI Platform for Mental Health Screening and Early Psychological Support",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

api_prefix = settings.API_PREFIX.rstrip("/")
app.include_router(auth.router, prefix=api_prefix)
app.include_router(users.router, prefix=api_prefix)
app.include_router(dashboard.router, prefix=api_prefix)
app.include_router(chat.router, prefix=api_prefix)
app.include_router(assessments.router, prefix=api_prefix)
app.include_router(exercises.router, prefix=api_prefix)
app.include_router(mood.router, prefix=api_prefix)
app.include_router(progress.router, prefix=api_prefix)
app.include_router(memory.router, prefix=api_prefix)
app.include_router(emergency_contacts.router, prefix=api_prefix)
app.include_router(videos.router, prefix=api_prefix)
app.include_router(audio.router, prefix=api_prefix)
app.include_router(reports.router, prefix=api_prefix)
app.include_router(therapists.router, prefix=api_prefix)


@app.get(f"{api_prefix}/health")
async def health_check():
    ollama_status = await ai_service.check_ollama_health()
    rag_status = rag_service.status()
    return {
        "status": "ok",
        "app": settings.APP_NAME,
        "ollama": ollama_status,
        "rag": rag_status,
    }
