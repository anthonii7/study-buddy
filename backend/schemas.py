"""Pydantic request and response models for every endpoint."""

import json
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator


def not_blank(value):
    """Strips spaces and rejects strings that are empty after stripping."""
    if value is None:
        return value
    value = value.strip()
    if not value:
        raise ValueError("cannot be empty")
    return value


# --- Auth ---
class UserCreate(BaseModel):
    username: str = Field(..., min_length=3, max_length=50, pattern=r"^[A-Za-z0-9_.-]+$",
                          examples=["anthony"])
    password: str = Field(..., min_length=8, max_length=128, examples=["studyhard123"])


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    created_at: datetime


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


# --- Documents ---
class DocumentCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=200, examples=["Streamlit notes"])
    topic: str = Field("General", min_length=1, max_length=50, examples=["Frontend"])
    content: str = Field(..., min_length=1, max_length=200_000)

    _clean = field_validator("title", "topic", "content")(not_blank)


class DocumentUpdate(BaseModel):
    title: str | None = Field(None, min_length=1, max_length=200)
    topic: str | None = Field(None, min_length=1, max_length=50)
    content: str | None = Field(None, min_length=1, max_length=200_000)

    _clean = field_validator("title", "topic", "content")(not_blank)


class DocumentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    topic: str
    filename: str | None
    chunk_count: int
    created_at: datetime
    updated_at: datetime


class DocumentDetail(DocumentOut):
    content: str


class SamplesLoaded(BaseModel):
    added: int
    skipped: int
    documents: list[DocumentOut]


# --- Asking ---
class AskRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=500,
                          examples=["How do I keep values between re-runs in Streamlit?"])
    topic: str | None = Field(None, max_length=50, examples=[None])
    document_ids: list[int] | None = Field(None, max_length=50)
    n_results: int = Field(3, ge=1, le=10)

    _clean = field_validator("question")(not_blank)


class Source(BaseModel):
    document_id: int
    title: str
    topic: str
    text: str
    distance: float


class AskResponse(BaseModel):
    question_id: int
    answer: str
    sources: list[Source]
    confidence: str


class QuestionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    question: str
    answer: str
    confidence: str
    sources: list[str]
    created_at: datetime

    @field_validator("sources", mode="before")
    @classmethod
    def parse_sources(cls, value):
        """Sources are stored as a JSON string in the database."""
        return json.loads(value) if isinstance(value, str) else value


# --- Stats / health ---
class StatsOut(BaseModel):
    document_count: int
    chunk_count: int
    question_count: int
    topics: list[str]


class HealthOut(BaseModel):
    status: str
    database: bool
    chromadb: bool
    ollama: str
    model_available: bool
    model: str
