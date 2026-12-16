"""Shared test setup: a separate database and ChromaDB folder, and helper fixtures."""

import os
import sys
import tempfile

import pytest

# Settings must be in place before the app is imported (the fixtures below import it)
TEST_DIR = tempfile.mkdtemp(prefix="study_buddy_test_")
os.environ["SECRET_KEY"] = "test-secret-key-not-for-production"
os.environ["DATABASE_URL"] = f"sqlite:///{TEST_DIR}/test.db"
os.environ["CHROMA_PATH"] = f"{TEST_DIR}/chroma"
os.environ["COLLECTION_NAME"] = "test_notes"
os.environ["OLLAMA_URL"] = "http://localhost:9"  # nothing listens here, so Ollama is "down" in tests

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


@pytest.fixture(autouse=True)
def fresh_data():
    """Every test starts with empty tables and an empty ChromaDB collection."""
    import rag_pipeline
    from database import Base, engine

    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    collection = rag_pipeline.get_collection()
    ids = collection.get(include=[])["ids"]
    if ids:
        collection.delete(ids=ids)
    yield


@pytest.fixture
def client():
    from fastapi.testclient import TestClient

    from main import app

    return TestClient(app)


def register_and_login(client, username="student1", password="studyhard123"):
    """Creates a user and returns the Authorization header for them."""
    client.post("/auth/register", json={"username": username, "password": password})
    token = client.post("/auth/token", data={"username": username, "password": password}).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def auth_headers(client):
    return register_and_login(client)
