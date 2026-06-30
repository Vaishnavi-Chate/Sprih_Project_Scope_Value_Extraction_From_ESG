from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "Emission Data Extraction RAG"
    app_env: str = "local"
    log_level: str = "INFO"

    database_url: str = "mysql+pymysql://emissions:emissions@mariadb:3306/emissions"
    qdrant_url: str = "http://qdrant:6333"
    qdrant_collection: str = "emission_report_chunks"

    storage_dir: Path = Field(default=Path("storage/raw"))
    evaluation_dir: Path = Field(default=Path("evaluation"))
    model_cache_dir: Path = Field(default=Path("model_cache"))

    enable_ocr: bool = True
    ocr_min_page_chars: int = 120
    max_ocr_pages: int = 30

    embedding_provider: str = "fastembed"
    fastembed_model: str = "BAAI/bge-small-en-v1.5"
    fastembed_batch_size: int = 32
    fastembed_threads: int = 0
    embedding_dimensions: int = 384

    llm_provider: str = "gemini"
    gemini_api_key: str = ""
    gemini_base_url: str = "https://generativelanguage.googleapis.com/v1beta"
    gemini_model: str = "gemini-2.5-flash"
    gemini_max_output_tokens: int = 700
    gemini_temperature: float = 0.0
    gemini_top_p: float = 0.9
    gemini_input_cost_per_million: float = 0.0
    gemini_output_cost_per_million: float = 0.0

    default_experiment: str = "prompt_v3"

    otel_service_name: str = "emission-rag-api"
    otel_exporter_otlp_endpoint: str = "http://jaeger:4318"
    tracing_enabled: bool = True

    request_timeout_seconds: int = 120


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    settings.storage_dir.mkdir(parents=True, exist_ok=True)
    settings.model_cache_dir.mkdir(parents=True, exist_ok=True)
    return settings
