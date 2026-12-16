"""Creating, reading, updating, and deleting notes - and keeping users' notes separate."""

from conftest import register_and_login

import rag_pipeline

NOTE = {"title": "Streamlit notes", "topic": "Frontend",
        "content": "# Session State\n\nst.session_state keeps values between re-runs."}


def test_create_read_update_delete(client, auth_headers):
    r = client.post("/documents", json=NOTE, headers=auth_headers)
    assert r.status_code == 201
    note = r.json()
    assert note["chunk_count"] == 1

    r = client.get("/documents", headers=auth_headers)
    assert [d["title"] for d in r.json()] == ["Streamlit notes"]

    r = client.put(f"/documents/{note['id']}", json={"title": "Streamlit basics"}, headers=auth_headers)
    assert r.status_code == 200
    assert r.json()["title"] == "Streamlit basics"

    r = client.delete(f"/documents/{note['id']}", headers=auth_headers)
    assert r.status_code == 204
    assert client.get(f"/documents/{note['id']}", headers=auth_headers).status_code == 404
    assert rag_pipeline.count_chunks(1) == 0  # its chunks were removed from ChromaDB too


def test_blank_note_returns_422(client, auth_headers):
    r = client.post("/documents", json={"title": "  ", "content": "text"}, headers=auth_headers)
    assert r.status_code == 422


def test_upload_text_file(client, auth_headers):
    files = {"file": ("sql_notes.txt", b"A JOIN combines rows from two tables.", "text/plain")}
    r = client.post("/documents/upload", files=files, data={"topic": "Databases"}, headers=auth_headers)
    assert r.status_code == 201
    assert r.json()["title"] == "Sql Notes"
    assert r.json()["topic"] == "Databases"


def test_upload_rejects_other_file_types(client, auth_headers):
    files = {"file": ("photo.png", b"\x89PNG", "image/png")}
    r = client.post("/documents/upload", files=files, headers=auth_headers)
    assert r.status_code == 400


def test_users_cannot_see_each_others_notes(client):
    alice = register_and_login(client, "alice")
    bob = register_and_login(client, "bob")
    note_id = client.post("/documents", json=NOTE, headers=alice).json()["id"]

    assert client.get("/documents", headers=bob).json() == []
    assert client.get(f"/documents/{note_id}", headers=bob).status_code == 404
    assert client.delete(f"/documents/{note_id}", headers=bob).status_code == 404
    assert client.get(f"/documents/{note_id}", headers=alice).status_code == 200


def test_load_sample_notes_skips_duplicates(client, auth_headers):
    first = client.post("/documents/samples", headers=auth_headers).json()
    assert first["added"] == 10
    second = client.post("/documents/samples", headers=auth_headers).json()
    assert second["added"] == 0
    assert second["skipped"] == 10
    stats = client.get("/stats", headers=auth_headers).json()
    assert stats["document_count"] == 10
    assert "Databases" in stats["topics"]
