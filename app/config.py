from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]

class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file='.env',
        env_file_encoding = 'utf-8',
        extra='ignore'
    )

    ollama_model: str = "gemma4:12b"
    ollama_temperature: float = Field(default=0.0, ge=0, le=2)

    chroma_collection_name: str = "python_programming_notes"
    chroma_persist_directory: Path = PROJECT_ROOT / "chroma_db"

    retrieval_threshold: float = Field(default=1, ge=0)
    default_top_k: int = Field(default=3, ge=0, le=10)

    checkpoint_db_path: Path = PROJECT_ROOT / "checkpoint.db"
    document_db_path: Path = PROJECT_ROOT / "documents.db"
    uploads_directory: Path = PROJECT_ROOT / "data" / "uploads"

settings = Settings()

