from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent.parent


class Settings(BaseSettings):
    APP_NAME: str = "MindCare AI"
    ENVIRONMENT: str = "development"
    DEBUG: bool = True
    API_PREFIX: str = "/api"
    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173"

    # Database
    DATABASE_URL: str = f"sqlite:///{(BASE_DIR / 'mindcare.db').as_posix()}"

    # Security / JWT
    JWT_SECRET_KEY: str = "dev-secret-change-in-production-mindcare-ai"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 1440

    # Ollama / LLM
    OLLAMA_BASE_URL: str = "http://localhost:11434"
    OLLAMA_MODEL: str = "llama3"
    OLLAMA_TIMEOUT_SECONDS: int = 180
    OLLAMA_TEMPERATURE: float = 0.6
    OLLAMA_NUM_CTX: int = 2048
    OLLAMA_NUM_PREDICT: int = 350

    # RAG / Embeddings / ChromaDB
    EMBEDDING_MODEL: str = "all-MiniLM-L6-v2"
    CHROMA_PERSIST_DIR: str = str(BASE_DIR / "chroma_db")
    CHROMA_COLLECTION_NAME: str = "mindcare_knowledge"
    RAG_TOP_K: int = 3
    RAG_MIN_RELEVANCE_SCORE: float = 0.25
    KNOWLEDGE_BASE_DIR: str = str(BASE_DIR / "knowledge_base")

    # Safety Classifier
    SAFETY_CLASSIFIER_ENABLED: bool = True
    SAFETY_CLASSIFIER_MODEL: str = "martin-ha/toxic-comment-model"
    SAFETY_CLASSIFIER_THRESHOLD: float = 0.75

    # Optional YouTube Data API v3 (falls back cleanly to curated videos when empty)
    YOUTUBE_API_KEY: str = ""
    YOUTUBE_SEARCH_ENABLED: bool = True

    # Generated Therapy Reports & Audio Media Directories
    REPORTS_DIR: str = str(BASE_DIR / "generated_reports")
    MEDIA_AUDIO_DIR: str = str(BASE_DIR / "media" / "audio")

    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def cors_origins_list(self) -> List[str]:
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()]


@lru_cache()
def get_settings() -> Settings:
    return Settings()
