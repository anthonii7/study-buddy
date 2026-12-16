# Capstone Proposal: Study Buddy

**Study Buddy is a study assistant where each student uploads their own course notes and asks questions that are answered only from those notes, with the sources shown.**

## User Story

As a **bootcamp student**, I want to **upload my course notes and ask questions about them** so that **I get answers based on what my course actually taught, with the exact note each answer came from, instead of a generic answer from the internet**.

## Required Components

| Requirement | How Study Buddy covers it |
|---|---|
| **FastAPI backend (3+ endpoints)** | `POST /auth/register`, `POST /auth/token`, `GET /auth/me`, `POST /documents` (upload a .txt/.md note), `GET /documents`, `DELETE /documents/{id}`, `POST /ask`, `GET /history`, `GET /health` |
| **SQLAlchemy (2+ related tables)** | `users` → `documents` (one user has many documents) and `users` → `questions` (one user has many saved questions and answers). Foreign keys on `user_id` |
| **Pydantic validation** | Request/response schemas for every endpoint: `UserCreate`, `Token`, `DocumentOut`, `AskRequest` (question 1-500 characters, not blank), `AskResponse`, `QuestionOut` |
| **JWT authentication** | Passwords hashed with bcrypt, login with OAuth2 form returns a JWT, `get_current_user` dependency on every document and question route. Each user only sees and searches their own notes |
| **RAG pipeline** | Uploaded notes are split into paragraph chunks and stored in ChromaDB with `user_id`, `document_id`, `source`, and `chunk_index` metadata. `/ask` retrieves the closest chunks for that user (optionally only from chosen documents), drops chunks past a distance threshold, and has Ollama (`llama3.2:1b`) answer only from them. Returns answer, sources, and confidence |
| **Streamlit frontend** | Login/register screen, a **My Notes** page (upload, list, delete), and a **Chat** page with source citations in expanders, a document filter in the sidebar, and past questions from `/history` |
| **Docker Compose** | Three services - `backend`, `frontend`, `ollama` - with named volumes for the SQLite database, ChromaDB data, and the model. Settings come from `.env`. The whole app runs with `docker compose up` |
| **5+ passing tests** | pytest with a separate test database: register/login, protected routes reject requests without a token, upload and list documents, a user can't delete another user's document, a blank question returns 422, the no-context fallback doesn't call the LLM. Runs in GitHub Actions |
| **README** | Setup, architecture diagram, database diagram, usage guide, model to pull |
| **requirements.txt** | One per service (`backend/`, `frontend/`) with ChromaDB versions pinned |

## Data Source

My own Coding Temple notes from Modules 1-8 (Python, SQL, REST APIs, FastAPI, Streamlit, embeddings, RAG, Docker) as `.txt` and `.md` files. A starter set is included for the demo, and users can upload their own notes from the app.

## Tech Stack

FastAPI + SQLAlchemy (SQLite) + Pydantic + JWT (bcrypt) + ChromaDB + Ollama (`llama3.2:1b`) + Streamlit + Docker Compose + pytest + GitHub Actions

It builds on two projects I already have working: my Module 5 Task Manager API (JWT auth and SQLAlchemy) and my Module 8 RAG Assistant (ChromaDB, Ollama, Streamlit chat, Docker Compose).

## Two Risks and Backup Plans

1. **The small model doesn't always follow instructions.** In Module 8, `llama3.2:1b` sometimes skipped citations or added information that wasn't in the notes. **Backup:** the sources are returned by the code from ChromaDB, not written by the model, so citations are always shown. The distance threshold stops off-topic questions before the model is called. If answers are still weak, `MODEL_NAME` in `.env` can switch to `llama3.2:3b` without code changes.
2. **Keeping each user's notes separate.** If ChromaDB isn't filtered correctly, one user could get answers from another user's notes. **Backup:** every chunk stores `user_id` and every query uses `where={"user_id": ...}`, and a test checks that a second user can't see or search the first user's documents. If metadata filtering causes problems, each user gets their own ChromaDB collection instead.

## Timeline

| Days | Focus |
|---|---|
| 1-2 | Proposal, architecture diagram, database schema |
| 3-4 | FastAPI + SQLAlchemy + JWT, document upload and CRUD |
| 5 | RAG pipeline per user with ChromaDB + Ollama |
| 6-7 | Streamlit login, notes page, chat page |
| 8 | Mid-capstone review |
| 9 | Docker Compose for all three services |
| 10 | Tests, GitHub Actions, error handling |
| 11 | README and diagrams |
| 12 | Presentation practice |
