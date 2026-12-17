# Study Buddy

Study Buddy is a full-stack AI app for asking questions about your own course notes. You create an account, add your notes (upload a `.txt`/`.md` file, paste text, or load the sample notes), and ask questions in a chat. The answer comes from a local LLM that only uses your notes, and every answer shows which notes it came from and how confident the match was.

Built for the Coding Temple AI Software Engineering capstone (Module 9).

## Features

- Register and log in with JWT authentication. Every user only sees their own notes and questions.
- Add notes by file upload, by pasting text, or by loading 10 sample course notes in one click.
- Edit and delete notes. Editing re-indexes the note so search stays up to date.
- Ask questions in a chat. Filter by topic (Python, Databases, APIs, Frontend, AI, DevOps).
- Answers cite their sources and show a confidence level (high, medium, low).
- If nothing in your notes is close enough, the app says so instead of letting the model guess.
- Question history is saved, and can be cleared.
- The sidebar shows your stats and the health of the database, ChromaDB, and Ollama.

## Tech Stack

| Layer | Technology |
|---|---|
| Backend API | FastAPI, Pydantic v2 |
| Database | SQLite with SQLAlchemy 2.0 |
| Authentication | JWT (python-jose), bcrypt password hashing (passlib) |
| Vector store | ChromaDB (cosine distance, all-MiniLM-L6-v2 embeddings) |
| LLM | Ollama running llama3.2:1b |
| Frontend | Streamlit |
| Deployment | Docker, Docker Compose |
| CI | GitHub Actions (tests, lint with ruff, Docker builds) |
| Testing | pytest, FastAPI TestClient |

## Architecture

```mermaid
flowchart LR
    U[User in browser] --> F[Streamlit frontend<br/>port 8501]
    F -- HTTP + JWT --> B[FastAPI backend<br/>port 8000]
    B --> DB[(SQLite<br/>users, documents, questions)]
    B --> C[(ChromaDB<br/>note chunks + embeddings)]
    B -- /api/chat --> O[Ollama<br/>llama3.2:1b]
```

All three services run in Docker Compose. The frontend talks to the backend at `http://backend:8000` and the backend talks to Ollama at `http://ollama:11434`, using the Compose service names.

### How a question is answered

1. The frontend sends the question (and the topic filter, if one is chosen) to `POST /ask` with the user's token.
2. The backend searches ChromaDB for the 3 closest chunks, filtered to that user's notes (and topic).
3. Chunks with a distance above the threshold (0.8) are dropped. If none are left, the backend returns a fallback answer and the model is never called.
4. The remaining chunks are put into the prompt, labeled with their note titles. The system prompt tells the model to answer only from that context.
5. Ollama generates the answer (temperature 0.1). The backend saves the question, answer, confidence, and sources to the database and returns them.

### How notes are indexed

When a note is created, uploaded, or edited, the backend splits it into chunks by paragraph (a heading is kept with the paragraph under it). Each chunk is stored in ChromaDB with metadata: `user_id`, `document_id`, `title`, `topic`, and `chunk_index`. The metadata is what makes the per-user and per-topic filters work. When a note is deleted or edited, its old chunks are removed first.

### Database schema

```mermaid
erDiagram
    USERS ||--o{ DOCUMENTS : owns
    USERS ||--o{ QUESTIONS : asks
    USERS {
        int id PK
        string username UK
        string hashed_password
        datetime created_at
    }
    DOCUMENTS {
        int id PK
        int user_id FK
        string title
        string topic
        string filename
        text content
        int chunk_count
        datetime created_at
        datetime updated_at
    }
    QUESTIONS {
        int id PK
        int user_id FK
        text question
        text answer
        string confidence
        float best_distance
        text sources
        datetime created_at
    }
```

Deleting a user deletes their documents and questions (cascade).

## Project Structure

```
study-buddy/
├── backend/
│   ├── main.py            # FastAPI app and all endpoints
│   ├── models.py          # SQLAlchemy models (User, Document, Question)
│   ├── schemas.py         # Pydantic request/response models
│   ├── auth.py            # password hashing, JWT, get_current_user
│   ├── rag_pipeline.py    # chunking, ChromaDB, retrieval, Ollama
│   ├── database.py        # engine and session
│   ├── config.py          # settings from environment variables
│   ├── tests/             # pytest tests (auth, CRUD, RAG)
│   ├── Dockerfile
│   └── requirements.txt
├── frontend/
│   ├── app.py             # Streamlit app
│   ├── api_client.py      # all calls to the backend
│   ├── Dockerfile
│   └── requirements.txt
├── sample_notes/          # sample course notes, one folder per topic
├── docker-compose.yml
├── .env.example
├── PROPOSAL.md
└── README.md
```

## Prerequisites

- [Docker Desktop](https://www.docker.com/products/docker-desktop/) (includes Docker Compose)
- About 3 GB of free disk space for the images and the model
- For running without Docker: Python 3.10+ and [Ollama](https://ollama.com)

## Setup

1. Clone the repo:

   ```bash
   git clone https://github.com/anthonii7/study-buddy.git
   cd study-buddy
   ```

2. Create your `.env` file and set a secret key:

   ```bash
   cp .env.example .env
   python3 -c "import secrets; print(secrets.token_hex(32))"
   ```

   Paste the printed value into `.env` as `SECRET_KEY=...`.

3. Start everything:

   ```bash
   docker compose up -d --build
   ```

4. Download the model into the Ollama container (only needed the first time):

   ```bash
   docker compose exec ollama ollama pull llama3.2:1b
   ```

5. Open the app at http://localhost:8501. The API docs are at http://localhost:8000/docs.

To stop: `docker compose down`. Your accounts, notes, and the model are kept in Docker volumes, so they are still there the next time you start it. `docker compose down -v` deletes them.

### Running without Docker

```bash
# terminal 1 - backend
cd backend
python3 -m venv venv && source venv/bin/activate
pip install -r requirements.txt
export SECRET_KEY=your-secret-key
uvicorn main:app --reload

# terminal 2 - frontend
cd frontend
pip install -r requirements.txt
streamlit run app.py
```

Ollama needs to be running on your machine (`ollama serve`) with `llama3.2:1b` pulled.

## Configuration

| Variable | Default | Description |
|---|---|---|
| `SECRET_KEY` | none (required) | Key used to sign JWTs. The backend won't start without it. |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | 60 | How long a login lasts |
| `MODEL_NAME` | llama3.2:1b | Ollama model used for answers |
| `CONFIDENCE_THRESHOLD` | 0.8 | Chunks with a distance above this are not used |
| `MAX_RESULTS` | 3 | How many chunks are retrieved per question |
| `OLLAMA_URL` | http://localhost:11434 | Set to `http://ollama:11434` in Compose |
| `DATABASE_URL` | sqlite:///./study_buddy.db | SQLAlchemy database URL |
| `CHROMA_PATH` | ./chroma_data | Where ChromaDB stores its data |

## Usage Guide

1. **Create an account** on the "Create account" tab. Usernames are 3-50 characters, passwords at least 8.
2. **Add notes** in the My Notes tab:
   - Upload a `.txt` or `.md` file (1 MB max) and pick a topic, or
   - Paste text with a title and topic, or
   - Click **Load sample notes** to add the 10 sample course notes.
3. **Ask a question** in the Chat tab, for example "What is the difference between a primary key and a foreign key?". Open **Sources** under the answer to see which notes were used.
4. **Filter by topic** in the sidebar to only search one subject.
5. **Edit or delete** a note by opening it in My Notes.
6. **Review past questions** in the History tab.

Example questions for the sample notes:

- What does a JOIN do in SQL?
- How do I protect an endpoint with JWT in FastAPI?
- What is the difference between a Docker image and a container?
- Why do we split documents into chunks?

## API Endpoints

All endpoints except register, token, health, and `/` need an `Authorization: Bearer <token>` header.

| Method | Endpoint | Description |
|---|---|---|
| POST | `/auth/register` | Create an account |
| POST | `/auth/token` | Log in, returns a JWT |
| GET | `/auth/me` | The logged-in user |
| GET | `/documents` | List your notes (optional `?topic=`) |
| POST | `/documents` | Create a note from text |
| POST | `/documents/upload` | Upload a `.txt` or `.md` file as a note |
| POST | `/documents/samples` | Add the sample notes (skips ones you already have) |
| GET | `/documents/{id}` | One note with its full text |
| PUT | `/documents/{id}` | Update a note's title, topic, or text (re-indexes it) |
| DELETE | `/documents/{id}` | Delete a note and its chunks |
| POST | `/ask` | Ask a question about your notes |
| GET | `/history` | Your past questions (optional `?limit=`) |
| DELETE | `/history` | Clear your question history |
| GET | `/stats` | Your note, chunk, and question counts and topics |
| GET | `/health` | Status of the database, ChromaDB, and Ollama |

Example:

```bash
curl -X POST http://localhost:8000/auth/token -d "username=anthony&password=studyhard123"

curl -X POST http://localhost:8000/ask \
  -H "Authorization: Bearer <token>" \
  -H "Content-Type: application/json" \
  -d '{"question": "What does a JOIN do?", "topic": "Databases"}'
```

```json
{
  "question_id": 1,
  "answer": "A JOIN combines rows from two tables using a column they share... (from: Databases Sql)",
  "sources": [{"document_id": 3, "title": "Databases Sql", "topic": "Databases", "text": "...", "distance": 0.41}],
  "confidence": "high"
}
```

## Error Handling

| Situation | What happens |
|---|---|
| Wrong username or password | 401, and the login form shows "Incorrect username or password" |
| Expired or missing token | 401, and the app logs the user out with a message |
| Empty question or blank note | 422 from Pydantic, shown as a message in the app |
| Wrong file type or file too big | 400 with a message |
| Someone else's note id | 404, the same as a note that doesn't exist |
| Ollama not running or too slow | 503 with a message saying what to do, the app stays usable |
| Backend not running | The app shows "Can't reach the Study Buddy API" instead of crashing |
| Nothing relevant in your notes | A fallback answer, and the model is not called |

## Testing

The tests use a separate temporary database and ChromaDB folder, and replace the LLM with a fake function, so Ollama does not need to be running.

```bash
cd backend
pip install -r requirements-dev.txt
pytest tests/ -v
```

24 tests in three files:

- `test_auth.py` - register, login, duplicate usernames, wrong password, protected routes, validation
- `test_crud.py` - create, read, update, delete, file upload, sample notes, and that users can't see each other's notes
- `test_rag.py` - chunking, confidence levels, asking with sources and history, the off-topic fallback, cleaning up the answer, topic filtering, Ollama being down, and the health check

GitHub Actions runs the tests, ruff, and both Docker builds on every push.

## Design Decisions

- **SQLite instead of PostgreSQL.** It's one file, needs no extra container, and is enough for a single-user study app. Because the app uses SQLAlchemy, switching to PostgreSQL only means changing `DATABASE_URL`.
- **Metadata filters instead of one collection per user.** All chunks are in one ChromaDB collection, and every search is filtered by `user_id`. This keeps the code simple, and the same filter also handles topics and specific notes.
- **A distance threshold before calling the LLM.** If no chunk is closer than 0.8, the app returns a fallback answer. This stops the model from making up answers to questions the notes don't cover, and it's faster.
- **Paragraph chunking with headings kept.** The notes are written in short sections, so splitting by paragraph keeps each chunk on one idea, and keeping the heading gives the chunk context.
- **A small model (llama3.2:1b) at temperature 0.1.** It runs on a laptop without a GPU, and low temperature keeps the answers close to the notes.
- **All API calls in `api_client.py`.** The Streamlit code never builds URLs or handles HTTP errors itself, so error messages are consistent.

## Problems I Hit

- **Ruff flagged `Depends()` in function defaults (B008).** That is how FastAPI is meant to be used, so I added FastAPI's functions to the allowed list in `ruff.toml` instead of changing the code.
- **The sample notes path broke depending on where I ran pytest from.** The default path was relative to the current folder, so I changed it to be relative to `config.py`.
- **The embedding model downloads the first time ChromaDB is used.** In Docker this happened on every rebuild and made the first question slow, so the model cache is kept in a volume (`chroma_cache`), the same fix as in my Module 8 project.
- **The model copied the note labels into its answers.** The context labeled each chunk like `[Note: Databases Sql]`, and llama3.2:1b started its answers with lines like that, sometimes with the wrong note name. Since the app already shows the sources under each answer, I told the model not to write note names, changed the labels to `Excerpt 1 (title):`, and added `clean_answer()` to remove any label lines that still get copied.
- **Ollama's default port was already used by the Ollama app on my Mac.** The container is mapped to port 11435 on the host. Inside Compose the backend still uses 11434.

## Known Limitations

- **The small model sometimes adds things that aren't in the notes.** When I asked "How do I protect an endpoint with JWT in FastAPI?", retrieval found the right section of the FastAPI note, but llama3.2:1b answered with a `@jwt_required()` decorator, which is from a different library and is not in the notes. The sources shown under the answer are still correct, so you can check the note. A bigger model (set `MODEL_NAME=llama3.2:3b` in `.env`) follows the context better but is slower.
- The threshold of 0.8 was picked by testing the sample notes. Notes written very differently may need a different value.

## Future Improvements

- PDF upload
- Streaming answers so text shows up as it is generated
- A quiz mode that writes practice questions from your notes
- PostgreSQL for multiple users at once
