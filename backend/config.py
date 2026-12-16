"""All settings for the Study Buddy backend, read from environment variables.

In Docker Compose the values come from the .env file (see .env.example).
"""

import os

BACKEND_DIR = os.path.dirname(os.path.abspath(__file__))


class Settings:
    """Application settings loaded from environment variables."""

    # Security - there is no default, so a missing key fails loudly instead of using a weak one
    SECRET_KEY: str = os.environ.get("SECRET_KEY", "")
    ALGORITHM: str = os.environ.get("ALGORITHM", "HS256")
    ACCESS_TOKEN_EXPIRE_MINUTES: int = int(os.environ.get("ACCESS_TOKEN_EXPIRE_MINUTES", "60"))

    # Database
    DATABASE_URL: str = os.environ.get("DATABASE_URL", "sqlite:///./study_buddy.db")

    # Ollama
    OLLAMA_URL: str = os.environ.get("OLLAMA_URL", "http://localhost:11434")
    MODEL_NAME: str = os.environ.get("MODEL_NAME", "llama3.2:1b")
    OLLAMA_TIMEOUT: int = int(os.environ.get("OLLAMA_TIMEOUT", "120"))

    # ChromaDB
    CHROMA_PATH: str = os.environ.get("CHROMA_PATH", "./chroma_data")
    COLLECTION_NAME: str = os.environ.get("COLLECTION_NAME", "study_notes")

    # RAG
    MAX_RESULTS: int = int(os.environ.get("MAX_RESULTS", "3"))
    CONFIDENCE_THRESHOLD: float = float(os.environ.get("CONFIDENCE_THRESHOLD", "0.8"))

    # Sample notes users can load with one click
    SAMPLE_DOCS_DIRECTORY: str = os.environ.get(
        "SAMPLE_DOCS_DIRECTORY", os.path.join(BACKEND_DIR, "..", "sample_notes")
    )


settings = Settings()

if not settings.SECRET_KEY:
    raise RuntimeError("SECRET_KEY is not set - copy .env.example to .env and set it")
