"""Study Buddy API.

    uvicorn main:app --reload
    then open http://localhost:8000/docs

Auth:       POST /auth/register, POST /auth/token, GET /auth/me
Notes:      GET/POST /documents, POST /documents/upload, POST /documents/samples,
            GET/PUT/DELETE /documents/{id}
Asking:     POST /ask, GET /history, DELETE /history
Info:       GET /stats, GET /health, GET /
"""

import json
import os

from fastapi import Depends, FastAPI, File, Form, HTTPException, UploadFile, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

import rag_pipeline
from auth import create_access_token, get_current_user, hash_password, verify_password
from config import settings
from database import Base, engine, get_db
from models import Document, Question, User
from schemas import (
    AskRequest,
    AskResponse,
    DocumentCreate,
    DocumentDetail,
    DocumentOut,
    DocumentUpdate,
    HealthOut,
    QuestionOut,
    SamplesLoaded,
    StatsOut,
    Token,
    UserCreate,
    UserOut,
)

MAX_UPLOAD_BYTES = 1_000_000
ALLOWED_EXTENSIONS = (".txt", ".md")

Base.metadata.create_all(bind=engine)

app = FastAPI(title="Study Buddy API", version="1.0",
              description="Upload your notes and ask questions answered only from them.")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_credentials=True,
                   allow_methods=["*"], allow_headers=["*"])


# ---------- Helpers ----------
def get_owned_document(document_id, user, db):
    """Returns the user's document, or 404. Other users' notes look like they don't exist."""
    document = db.query(Document).filter(Document.id == document_id, Document.user_id == user.id).first()
    if document is None:
        raise HTTPException(status_code=404, detail="Note not found")
    return document


def save_document(db, user, title, topic, content, filename=None):
    """Creates a Document row, indexes it in ChromaDB, and returns it."""
    document = Document(user_id=user.id, title=title, topic=topic, content=content, filename=filename)
    db.add(document)
    db.commit()
    db.refresh(document)
    document.chunk_count = rag_pipeline.index_document(document)
    db.commit()
    db.refresh(document)
    return document


# ---------- Auth ----------
@app.post("/auth/register", response_model=UserOut, status_code=201, tags=["Auth"])
def register(user_in: UserCreate, db: Session = Depends(get_db)):
    """Creates an account. Usernames must be unique."""
    if db.query(User).filter(User.username == user_in.username).first():
        raise HTTPException(status_code=400, detail="That username is already taken")
    user = User(username=user_in.username, hashed_password=hash_password(user_in.password))
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@app.post("/auth/token", response_model=Token, tags=["Auth"])
def login(form: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    """Logs in with username and password (form data) and returns a JWT."""
    user = db.query(User).filter(User.username == form.username).first()
    if user is None or not verify_password(form.password, user.hashed_password):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED,
                            detail="Incorrect username or password",
                            headers={"WWW-Authenticate": "Bearer"})
    return Token(access_token=create_access_token(user.username))


@app.get("/auth/me", response_model=UserOut, tags=["Auth"])
def me(user: User = Depends(get_current_user)):
    """Returns the logged-in user."""
    return user


# ---------- Notes ----------
@app.get("/documents", response_model=list[DocumentOut], tags=["Notes"])
def list_documents(topic: str | None = None, user: User = Depends(get_current_user),
                   db: Session = Depends(get_db)):
    """Lists the user's notes, newest first. Optional ?topic= filter."""
    query = db.query(Document).filter(Document.user_id == user.id)
    if topic:
        query = query.filter(Document.topic == topic)
    return query.order_by(Document.created_at.desc()).all()


@app.post("/documents", response_model=DocumentDetail, status_code=201, tags=["Notes"])
def create_document(doc_in: DocumentCreate, user: User = Depends(get_current_user),
                    db: Session = Depends(get_db)):
    """Creates a note from typed or pasted text."""
    return save_document(db, user, doc_in.title, doc_in.topic, doc_in.content)


@app.post("/documents/upload", response_model=DocumentDetail, status_code=201, tags=["Notes"])
async def upload_document(file: UploadFile = File(...), topic: str = Form("General"),
                          title: str | None = Form(None), user: User = Depends(get_current_user),
                          db: Session = Depends(get_db)):
    """Uploads a .txt or .md file as a note."""
    filename = file.filename or ""
    if not filename.lower().endswith(ALLOWED_EXTENSIONS):
        raise HTTPException(status_code=400, detail="Only .txt and .md files can be uploaded")
    raw = await file.read()
    if len(raw) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=400, detail="That file is too large (1 MB max)")
    try:
        content = raw.decode("utf-8").strip()
    except UnicodeDecodeError as error:
        raise HTTPException(status_code=400, detail="The file must be plain UTF-8 text") from error
    if not content:
        raise HTTPException(status_code=400, detail="That file is empty")
    topic = topic.strip() or "General"
    title = (title or "").strip() or os.path.splitext(filename)[0].replace("_", " ").title()
    return save_document(db, user, title[:200], topic[:50], content, filename=filename)


@app.post("/documents/samples", response_model=SamplesLoaded, status_code=201, tags=["Notes"])
def load_sample_notes(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Adds the sample course notes to the user's account (skips ones already added).

    Each folder inside the samples directory is a topic, e.g. sample_notes/Databases/databases_sql.txt.
    """
    folder = settings.SAMPLE_DOCS_DIRECTORY
    if not os.path.isdir(folder):
        raise HTTPException(status_code=404, detail="Sample notes folder not found")
    existing = {d.filename for d in db.query(Document).filter(Document.user_id == user.id).all()}
    added, skipped = [], 0
    for topic in sorted(os.listdir(folder)):
        topic_dir = os.path.join(folder, topic)
        if not os.path.isdir(topic_dir):
            continue
        for filename in sorted(os.listdir(topic_dir)):
            if not filename.endswith(ALLOWED_EXTENSIONS):
                continue
            if filename in existing:
                skipped += 1
                continue
            with open(os.path.join(topic_dir, filename), encoding="utf-8") as f:
                content = f.read().strip()
            title = os.path.splitext(filename)[0].replace("_", " ").title()
            added.append(save_document(db, user, title, topic, content, filename=filename))
    return SamplesLoaded(added=len(added), skipped=skipped, documents=added)


@app.get("/documents/{document_id}", response_model=DocumentDetail, tags=["Notes"])
def get_document(document_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Returns one note with its full text."""
    return get_owned_document(document_id, user, db)


@app.put("/documents/{document_id}", response_model=DocumentDetail, tags=["Notes"])
def update_document(document_id: int, doc_in: DocumentUpdate, user: User = Depends(get_current_user),
                    db: Session = Depends(get_db)):
    """Updates a note's title, topic, or text, then re-indexes it."""
    document = get_owned_document(document_id, user, db)
    changes = doc_in.model_dump(exclude_unset=True, exclude_none=True)
    if not changes:
        raise HTTPException(status_code=400, detail="Nothing to update")
    for field, value in changes.items():
        setattr(document, field, value)
    db.commit()
    document.chunk_count = rag_pipeline.index_document(document)
    db.commit()
    db.refresh(document)
    return document


@app.delete("/documents/{document_id}", status_code=204, tags=["Notes"])
def delete_document(document_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Deletes a note and its chunks in ChromaDB."""
    document = get_owned_document(document_id, user, db)
    rag_pipeline.remove_document(document.id)
    db.delete(document)
    db.commit()


# ---------- Asking ----------
@app.post("/ask", response_model=AskResponse, tags=["Ask"])
def ask(request: AskRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Answers a question from the user's own notes and saves it to their history."""
    try:
        result = rag_pipeline.answer_question(user.id, request.question, request.topic,
                                              request.document_ids, request.n_results)
    except rag_pipeline.OllamaError as error:
        raise HTTPException(status_code=503, detail=str(error)) from error

    titles = list(dict.fromkeys(s["title"] for s in result["sources"]))  # unique, in order
    question = Question(user_id=user.id, question=request.question, answer=result["answer"],
                        confidence=result["confidence"], best_distance=result["best_distance"],
                        sources=json.dumps(titles))
    db.add(question)
    db.commit()
    db.refresh(question)
    return AskResponse(question_id=question.id, answer=result["answer"],
                       sources=result["sources"], confidence=result["confidence"])


@app.get("/history", response_model=list[QuestionOut], tags=["Ask"])
def history(limit: int = 50, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """The user's past questions and answers, newest first."""
    limit = max(1, min(limit, 200))
    return (db.query(Question).filter(Question.user_id == user.id)
            .order_by(Question.created_at.desc(), Question.id.desc()).limit(limit).all())


@app.delete("/history", status_code=204, tags=["Ask"])
def clear_history(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Deletes all of the user's saved questions."""
    db.query(Question).filter(Question.user_id == user.id).delete()
    db.commit()


# ---------- Info ----------
@app.get("/stats", response_model=StatsOut, tags=["Info"])
def stats(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Counts for the logged-in user's dashboard."""
    documents = db.query(Document).filter(Document.user_id == user.id).all()
    question_count = db.query(Question).filter(Question.user_id == user.id).count()
    return StatsOut(document_count=len(documents),
                    chunk_count=sum(d.chunk_count for d in documents),
                    question_count=question_count,
                    topics=sorted({d.topic for d in documents}))


@app.get("/health", response_model=HealthOut, tags=["Info"])
def health(db: Session = Depends(get_db)):
    """Checks the database, ChromaDB, and Ollama. "healthy" only if all of them work."""
    try:
        db.execute(text("SELECT 1"))
        database_ok = True
    except SQLAlchemyError:
        database_ok = False
    try:
        rag_pipeline.get_collection()
        chroma_ok = True
    except (ValueError, RuntimeError, OSError):
        chroma_ok = False
    ollama_ok, model_ok = rag_pipeline.check_ollama()
    status_text = "healthy" if database_ok and chroma_ok and ollama_ok and model_ok else "degraded"
    return HealthOut(status=status_text, database=database_ok, chromadb=chroma_ok,
                     ollama="connected" if ollama_ok else "unavailable",
                     model_available=model_ok, model=settings.MODEL_NAME)


@app.get("/", tags=["Info"])
def root():
    """Simple check that the API is running."""
    return {"message": "Study Buddy API running", "docs": "/docs"}
