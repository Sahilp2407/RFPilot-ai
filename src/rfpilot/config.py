"""Application configuration and configurable LLM/Embedding provider factories."""

from __future__ import annotations

import importlib
import re
from functools import lru_cache
from pathlib import Path
from typing import Any, Literal

from dotenv import load_dotenv
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(PROJECT_ROOT / ".env", override=False)


class Settings(BaseSettings):
    """Centralized settings loaded from environment variables or .env file."""

    model_config = SettingsConfigDict(
        env_file=str(PROJECT_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    llm_provider: Literal["openai", "groq", "google", "google-gla", "anthropic", "openai-compatible"] = Field(
        default="openai", alias="LLM_PROVIDER"
    )
    llm_model: str = Field(default="gpt-4o-mini", alias="LLM_MODEL")

    openai_api_key: str | None = Field(default=None, alias="OPENAI_API_KEY")
    groq_api_key: str | None = Field(default=None, alias="GROQ_API_KEY")
    gemini_api_key: str | None = Field(default=None, alias="GEMINI_API_KEY")
    anthropic_api_key: str | None = Field(default=None, alias="ANTHROPIC_API_KEY")
    openai_base_url: str | None = Field(default=None, alias="OPENAI_BASE_URL")

    embedding_provider: Literal["huggingface", "openai", "google"] = Field(
        default="huggingface", alias="EMBEDDING_PROVIDER"
    )
    embedding_model: str = Field(default="all-MiniLM-L6-v2", alias="EMBEDDING_MODEL")

    rfpilot_db_path: str = Field(default="data/rfpilot.db", alias="RFPILOT_DB_PATH")
    rfpilot_chroma_dir: str = Field(default="data/chroma_db", alias="RFPILOT_CHROMA_DIR")
    rfpilot_checkpoint_db: str = Field(
        default="data/rfpilot_checkpoints.db", alias="RFPILOT_CHECKPOINT_DB"
    )
    log_level: str = Field(default="INFO", alias="LOG_LEVEL")

    @property
    def db_path(self) -> Path:
        p = Path(self.rfpilot_db_path)
        return p if p.is_absolute() else PROJECT_ROOT / p

    @property
    def chroma_dir(self) -> Path:
        p = Path(self.rfpilot_chroma_dir)
        return p if p.is_absolute() else PROJECT_ROOT / p

    @property
    def checkpoint_db_path(self) -> Path:
        p = Path(self.rfpilot_checkpoint_db)
        return p if p.is_absolute() else PROJECT_ROOT / p

    @property
    def uploads_dir(self) -> Path:
        return PROJECT_ROOT / "data" / "uploads"

    @property
    def exports_dir(self) -> Path:
        return PROJECT_ROOT / "data" / "exports"

    @property
    def synthetic_kb_dir(self) -> Path:
        return PROJECT_ROOT / "data" / "synthetic_kb"

    def has_active_llm_credentials(self) -> bool:
        """Check whether credentials exist for the configured LLM provider."""
        if self.llm_provider == "openai":
            return bool(self.openai_api_key)
        if self.llm_provider == "groq":
            return bool(self.groq_api_key)
        if self.llm_provider in {"google", "google-gla"}:
            return bool(self.gemini_api_key)
        if self.llm_provider == "anthropic":
            return bool(self.anthropic_api_key)
        if self.llm_provider == "openai-compatible":
            return bool(self.openai_base_url)
        return False


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached application settings."""
    return Settings()


def get_pydantic_ai_model(settings: Settings | None = None) -> Any:
    """Build a Pydantic AI model identifier or model instance from settings."""
    cfg = settings or get_settings()
    if cfg.llm_provider == "groq":
        from pydantic_ai.models.openai import OpenAIChatModel
        from pydantic_ai.providers.openai import OpenAIProvider

        provider = OpenAIProvider(
            base_url="https://api.groq.com/openai/v1",
            api_key=cfg.groq_api_key or "",
        )
        return OpenAIChatModel(cfg.llm_model, provider=provider)

    if cfg.llm_provider == "openai-compatible":
        from pydantic_ai.models.openai import OpenAIChatModel
        from pydantic_ai.providers.openai import OpenAIProvider

        provider = OpenAIProvider(
            base_url=cfg.openai_base_url or "http://localhost:11434/v1",
            api_key=cfg.openai_api_key or "ollama",
        )
        return OpenAIChatModel(cfg.llm_model, provider=provider)

    provider_prefix = "google" if cfg.llm_provider == "google-gla" else cfg.llm_provider
    return f"{provider_prefix}:{cfg.llm_model}"


def resolve_output_type(
    schema: type[Any],
    model: Any | None = None,
    settings: Settings | None = None,
) -> Any:
    """Use PromptedOutput for Groq to avoid strict server-side tool_use_failed 400 errors."""
    if model is not None:
        return schema
    cfg = settings or get_settings()
    if cfg.llm_provider == "groq":
        from pydantic_ai import PromptedOutput

        return PromptedOutput(schema)
    return schema


def get_embeddings(settings: Settings | None = None) -> Any:
    """Instantiate the configured LangChain Embeddings model."""
    cfg = settings or get_settings()
    if cfg.embedding_provider == "openai":
        from langchain_openai import OpenAIEmbeddings

        return OpenAIEmbeddings(model=cfg.embedding_model, api_key=cfg.openai_api_key)
    if cfg.embedding_provider == "google":
        try:
            mod = importlib.import_module("langchain_google_genai")
        except ImportError as exc:
            raise ImportError(
                "Install 'langchain-google-genai' to use EMBEDDING_PROVIDER=google."
            ) from exc

        return mod.GoogleGenerativeAIEmbeddings(
            model=cfg.embedding_model, google_api_key=cfg.gemini_api_key
        )
    from langchain_huggingface import HuggingFaceEmbeddings

    return HuggingFaceEmbeddings(model_name=cfg.embedding_model)


def get_chroma_collection_name(settings: Settings | None = None) -> str:
    """Generate a collection name scoped to the embedding model to avoid dimension mismatches."""
    cfg = settings or get_settings()
    slug = re.sub(r"[^a-zA-Z0-9_]", "_", cfg.embedding_model.lower()).strip("_")
    return f"rfpilot_kb__{cfg.embedding_provider}_{slug}"[:60]
