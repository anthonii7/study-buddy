"""The RAG pipeline. The LLM is replaced with a fake in these tests, so Ollama isn't needed."""

import pytest
from conftest import register_and_login

import rag_pipeline

SQL_NOTE = {"title": "SQL notes", "topic": "Databases",
            "content": "JOINs\nA JOIN combines rows from two tables using a shared column."}
STREAMLIT_NOTE = {"title": "Streamlit notes", "topic": "Frontend",
                  "content": "Session state\nst.session_state keeps values between re-runs of the script."}


@pytest.fixture
def fake_llm(monkeypatch):
    """Replaces Ollama with a function that records what it was given."""
    calls = []

    def fake_generate(question, chunks):
        calls.append([c["title"] for c in chunks])
        return "A JOIN combines rows from two tables. (from: SQL notes)"

    monkeypatch.setattr(rag_pipeline, "generate", fake_generate)
    return calls


def test_chunk_text_joins_headings_to_paragraphs():
    chunks = rag_pipeline.chunk_text("# Title\n\n## Part\n\nFirst paragraph.\n\nSecond paragraph.")
    assert chunks == ["# Title\n## Part\nFirst paragraph.", "Second paragraph."]


@pytest.mark.parametrize("distance, expected", [(0.3, "high"), (0.6, "medium"), (0.9, "low")])
def test_confidence_level(distance, expected):
    assert rag_pipeline.confidence_level(distance) == expected


def test_ask_returns_answer_with_sources_and_saves_history(client, auth_headers, fake_llm):
    client.post("/documents", json=SQL_NOTE, headers=auth_headers)
    client.post("/documents", json=STREAMLIT_NOTE, headers=auth_headers)

    r = client.post("/ask", json={"question": "What does a JOIN do?", "topic": "Databases"},
                    headers=auth_headers)
    assert r.status_code == 200
    data = r.json()
    assert data["answer"].startswith("A JOIN")
    assert data["confidence"] in ("high", "medium", "low")
    assert {s["title"] for s in data["sources"]} == {"SQL notes"}  # topic filter kept only Databases

    history = client.get("/history", headers=auth_headers).json()
    assert history[0]["question"] == "What does a JOIN do?"
    assert history[0]["sources"] == ["SQL notes"]


def test_off_topic_question_never_reaches_the_llm(client, auth_headers, fake_llm, monkeypatch):
    client.post("/documents", json=SQL_NOTE, headers=auth_headers)
    # a strict threshold means no chunk is close enough, so the fallback answers
    monkeypatch.setattr(rag_pipeline.settings, "CONFIDENCE_THRESHOLD", 0.01)
    r = client.post("/ask", json={"question": "What is the best chocolate chip cookie recipe?"},
                    headers=auth_headers)
    assert r.json()["answer"] == rag_pipeline.NO_CONTEXT_ANSWER
    assert r.json()["sources"] == []
    assert fake_llm == []  # the model was never called


def test_ask_with_no_notes(client, auth_headers, fake_llm):
    r = client.post("/ask", json={"question": "What does a JOIN do?"}, headers=auth_headers)
    assert r.json()["answer"] == rag_pipeline.NO_NOTES_ANSWER
    assert fake_llm == []


def test_questions_only_search_your_own_notes(client, fake_llm):
    alice = register_and_login(client, "alice")
    bob = register_and_login(client, "bob")
    client.post("/documents", json=SQL_NOTE, headers=alice)

    r = client.post("/ask", json={"question": "What does a JOIN do?"}, headers=bob)
    assert r.json()["answer"] == rag_pipeline.NO_NOTES_ANSWER  # bob can't use alice's notes
    assert fake_llm == []


def test_blank_question_returns_422(client, auth_headers):
    r = client.post("/ask", json={"question": "   "}, headers=auth_headers)
    assert r.status_code == 422


def test_ask_returns_503_when_ollama_is_down(client, auth_headers):
    client.post("/documents", json=SQL_NOTE, headers=auth_headers)
    r = client.post("/ask", json={"question": "What does a JOIN do?"}, headers=auth_headers)
    assert r.status_code == 503
    assert "isn't running" in r.json()["detail"]


def test_health_returns_200(client):
    r = client.get("/health")
    assert r.status_code == 200
    data = r.json()
    assert data["database"] is True
    assert data["chromadb"] is True
    assert data["ollama"] == "unavailable"


def test_clean_answer_removes_copied_labels():
    raw = "[Note: Docker Rag]\nA container is a running image.\nExcerpt 2 (SQL notes):"
    assert rag_pipeline.clean_answer(raw) == "A container is a running image."
