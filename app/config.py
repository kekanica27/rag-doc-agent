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

    ollama_model: str = "gemma4:e4b"
    #ollama_model: str = "gemma4:12b"
    ollama_temperature: float = Field(default=0.0, ge=0, le=2)
    # Ollama silently drops text beyond its context window, so set the size explicitly.
    ollama_num_ctx: int = Field(default=8192, ge=2048)
    # Must leave room for the prompt and answer: 16,000 characters is roughly 4,000-5,000 tokens.
    summary_section_chars: int = Field(default=16000, ge=1000)

    chroma_collection_name: str = "python_programming_notes"
    chroma_persist_directory: Path = PROJECT_ROOT / "chroma_db"

    # Passage length in characters. A short passage holds a fact or two, so it matches a specific question
    # closely; 1,000 put the price of a product in one passage with six other facts, too far from "price" to count.
    # Changing it affects only documents uploaded afterwards.
    chunk_size: int = Field(default=400, ge=100)
    chunk_overlap: int = Field(default=80, ge=0)

    # Largest distance that counts as a match. Real questions measured about 0.75-1.2, unrelated ones 1.45 and up.
    retrieval_threshold: float = Field(default=1.3, ge=0)
    default_top_k: int = Field(default=3, ge=0, le=10)
    # Searching every document needs more passages, so one document does not take all the places.
    all_documents_top_k: int = Field(default=5, ge=1, le=10)
    # Comparing documents as a whole summarizes each one, which takes a while the first time.
    compare_max_documents: int = Field(default=5, ge=2)

    checkpoint_db_path: Path = PROJECT_ROOT / "checkpoint.db"
    document_db_path: Path = PROJECT_ROOT / "documents.db"
    uploads_directory: Path = PROJECT_ROOT / "data" / "uploads"
    max_upload_mb: int = Field(default=20, ge=1)

settings = Settings()

