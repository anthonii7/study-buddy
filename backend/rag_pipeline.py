"""The RAG pipeline: chunk notes, store them in ChromaDB per user, retrieve, and generate answers.

Every chunk stores the owner's user_id, so a user only ever searches their own notes.

Answering one question:
    retrieve()  ->  confidence_level()  ->  filter_by_threshold()  ->  build_messages()  ->  generate()
"""

import re

import chromadb
import requests

from config import settings

HIGH_CONFIDENCE = 0.5     # best distance below this = high
MEDIUM_CONFIDENCE = 0.8   # best distance below this = medium, otherwise low

NO_NOTES_ANSWER = "You don't have any notes yet. Add some on the My Notes page first."
NO_CONTEXT_ANSWER = "I don't have information about that in your notes."
NO_MATCH_ANSWER = "None of your notes match the selected topic or notes. Try a different filter."

SYSTEM_PROMPT = (
    "You are Study Buddy, a study assistant that answers questions from the student's own notes.\n"
    "Rules:\n"
    "1. Answer ONLY using the context provided. Never make up information.\n"
    "2. If the context does not answer the question, say \"I don't know\" and nothing else.\n"
    "3. Do not write note titles or labels in your answer. The app shows the sources separately.\n"
    "4. Keep the answer clear and under 150 words."
)


class OllamaError(Exception):
    """Raised when Ollama can't be reached or can't answer."""


# ---------- Chunking ----------
def chunk_text(content):
    """Splits a note into paragraph chunks.

    Paragraphs are separated by a blank line. A heading line is joined to the
    paragraph after it, so a chunk is never just a title on its own.
    """
    paragraphs = [p.strip() for p in content.replace("\r\n", "\n").split("\n\n") if p.strip()]
    chunks = []
    heading = ""
    for para in paragraphs:
        is_heading = para.startswith("#") or (len(para) < 60 and "\n" not in para and not para.endswith("."))
        if is_heading:
            heading = (heading + "\n" + para).strip()
            continue
        chunks.append((heading + "\n" + para).strip() if heading else para)
        heading = ""
    if heading:  # a note that is only a heading still gets one chunk
        chunks.append(heading)
    return chunks


# ---------- ChromaDB ----------
_client = None


def get_collection():
    """Returns the ChromaDB collection (cosine distance), opening the database once."""
    global _client
    if _client is None:
        _client = chromadb.PersistentClient(path=settings.CHROMA_PATH)
    return _client.get_or_create_collection(settings.COLLECTION_NAME,
                                            configuration={"hnsw": {"space": "cosine"}})


def remove_document(document_id):
    """Deletes every chunk that belongs to a document."""
    get_collection().delete(where={"document_id": document_id})


def index_document(document):
    """Chunks a Document row and stores the chunks. Returns the number of chunks.

    Old chunks are removed first, so editing a note never leaves stale text behind.
    """
    remove_document(document.id)
    chunks = chunk_text(document.content)
    if not chunks:
        return 0
    get_collection().add(
        ids=[f"doc{document.id}_chunk{i}" for i in range(len(chunks))],
        documents=chunks,
        metadatas=[{
            "user_id": document.user_id,
            "document_id": document.id,
            "title": document.title,
            "topic": document.topic,
            "chunk_index": i,
        } for i in range(len(chunks))],
    )
    return len(chunks)


def build_filter(user_id, topic=None, document_ids=None):
    """Builds the ChromaDB where-filter: always the user, optionally a topic and specific notes."""
    conditions = [{"user_id": user_id}]
    if topic:
        conditions.append({"topic": topic})
    if document_ids:
        conditions.append({"document_id": {"$in": list(document_ids)}})
    return conditions[0] if len(conditions) == 1 else {"$and": conditions}


def count_chunks(user_id):
    """Number of chunks stored for one user."""
    return len(get_collection().get(where={"user_id": user_id}, include=[])["ids"])


# ---------- Retrieval ----------
def retrieve(user_id, question, topic=None, document_ids=None, n_results=None):
    """Finds the user's chunks closest to the question.

    Returns a list of {"document_id", "title", "topic", "text", "distance"}, best match first.
    """
    where = build_filter(user_id, topic, document_ids)
    available = len(get_collection().get(where=where, include=[])["ids"])
    if available == 0:
        return []
    results = get_collection().query(query_texts=[question],
                                     n_results=min(n_results or settings.MAX_RESULTS, available),
                                     where=where)
    return [
        {"document_id": meta["document_id"], "title": meta["title"], "topic": meta["topic"],
         "text": text, "distance": round(dist, 3)}
        for text, meta, dist in zip(results["documents"][0], results["metadatas"][0], results["distances"][0])
    ]


def confidence_level(best_distance):
    """Turns the best chunk's distance into high / medium / low."""
    if best_distance < HIGH_CONFIDENCE:
        return "high"
    if best_distance < MEDIUM_CONFIDENCE:
        return "medium"
    return "low"


def filter_by_threshold(chunks, max_distance=None):
    """Guardrail: keeps only chunks closer than the threshold."""
    max_distance = settings.CONFIDENCE_THRESHOLD if max_distance is None else max_distance
    return [c for c in chunks if c["distance"] < max_distance]


# ---------- Generation ----------
def build_messages(question, chunks):
    """System rules, then each chunk labeled with its note title, then the question."""
    context = "\n\n".join(f"Excerpt {i} ({c['title']}):\n{c['text']}" for i, c in enumerate(chunks, start=1))
    return [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": f"CONTEXT:\n{context}\n\nQUESTION: {question}"},
    ]


def clean_answer(text):
    """Removes label lines the model sometimes copies from the context, like "[Note: Docker Rag]"."""
    lines = [line for line in text.strip().splitlines()
             if not re.match(r"^\s*(\[Note:.*\]|Excerpt \d+.*:)\s*$", line)]
    return "\n".join(lines).strip()


def generate(question, chunks):
    """Asks Ollama to answer from the chunks. Raises OllamaError if it can't."""
    payload = {
        "model": settings.MODEL_NAME,
        "messages": build_messages(question, chunks),
        "stream": False,
        "options": {"temperature": 0.1},
    }
    try:
        response = requests.post(f"{settings.OLLAMA_URL}/api/chat", json=payload,
                                 timeout=settings.OLLAMA_TIMEOUT)
    except requests.exceptions.Timeout as error:
        raise OllamaError("The model took too long to answer. Try again in a moment.") from error
    except requests.exceptions.ConnectionError as error:
        raise OllamaError("The AI model isn't running right now. Try again in a minute.") from error
    if response.status_code == 404:
        raise OllamaError(f"Model {settings.MODEL_NAME} isn't downloaded yet. "
                          f"Run: docker compose exec ollama ollama pull {settings.MODEL_NAME}")
    if not response.ok:
        raise OllamaError(f"The AI model returned an error ({response.status_code}).")
    return clean_answer(response.json()["message"]["content"])


def answer_question(user_id, question, topic=None, document_ids=None, n_results=None, max_distance=None):
    """The full pipeline for one question.

    Returns {"answer", "sources", "confidence", "best_distance"}. If nothing is
    close enough, it returns a fallback answer without calling the model, so the
    model never gets the chance to make something up.
    """
    chunks = retrieve(user_id, question, topic, document_ids, n_results)
    if not chunks:
        answer = NO_NOTES_ANSWER if count_chunks(user_id) == 0 else NO_MATCH_ANSWER
        return {"answer": answer, "sources": [], "confidence": "none", "best_distance": None}

    best = chunks[0]["distance"]
    confidence = confidence_level(best)
    relevant = filter_by_threshold(chunks, max_distance)
    if not relevant:
        return {"answer": NO_CONTEXT_ANSWER, "sources": [], "confidence": confidence, "best_distance": best}

    answer = generate(question, relevant)
    return {"answer": answer, "sources": relevant, "confidence": confidence, "best_distance": best}


def check_ollama():
    """Returns (ollama_reachable, model_downloaded)."""
    try:
        r = requests.get(f"{settings.OLLAMA_URL}/api/tags", timeout=5)
        models = [m["name"] for m in r.json().get("models", [])]
        return r.ok, settings.MODEL_NAME in models
    except (requests.exceptions.RequestException, ValueError):
        return False, False
