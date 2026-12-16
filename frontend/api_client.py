"""Every call from the Streamlit app to the Study Buddy API goes through this file.

Errors come back as ApiError with a message that is safe to show to the user.
"""

import os

import requests

API_URL = os.environ.get("API_URL", "http://localhost:8000")
TIMEOUT = 30
ASK_TIMEOUT = 180  # the model can take a while on a laptop


class ApiError(Exception):
    """An API problem with a user-friendly message and the HTTP status (0 if unreachable)."""

    def __init__(self, message, status=0):
        super().__init__(message)
        self.message = message
        self.status = status


def _error_message(response):
    """Turns an error response into one readable sentence."""
    try:
        detail = response.json().get("detail")
    except ValueError:
        return f"Something went wrong (error {response.status_code})."
    if isinstance(detail, list) and detail:  # 422 validation errors come back as a list
        field = detail[0].get("loc", ["", "input"])[-1]
        return f"Please check the {field}: {detail[0].get('msg', 'invalid value')}."
    return detail or f"Something went wrong (error {response.status_code})."


def _request(method, path, token=None, timeout=TIMEOUT, **kwargs):
    """Sends a request and returns the JSON body (or None for 204). Raises ApiError."""
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    try:
        response = requests.request(method, f"{API_URL}{path}", headers=headers, timeout=timeout, **kwargs)
    except requests.exceptions.ConnectionError as error:
        raise ApiError("Can't reach the Study Buddy API. Is the backend running?") from error
    except requests.exceptions.Timeout as error:
        raise ApiError("The request took too long. Please try again.") from error

    if response.status_code == 401 and token:
        raise ApiError("Your session expired. Please log in again.", 401)
    if not response.ok:
        raise ApiError(_error_message(response), response.status_code)
    return None if response.status_code == 204 else response.json()


# --- Auth ---
def register(username, password):
    """Creates an account."""
    return _request("POST", "/auth/register", json={"username": username, "password": password})


def login(username, password):
    """Logs in and returns the access token."""
    data = _request("POST", "/auth/token", data={"username": username, "password": password})
    return data["access_token"]


# --- Notes ---
def list_documents(token, topic=None):
    """The user's notes, optionally only one topic."""
    return _request("GET", "/documents", token, params={"topic": topic} if topic else None)


def get_document(token, document_id):
    """One note with its full text."""
    return _request("GET", f"/documents/{document_id}", token)


def create_document(token, title, topic, content):
    """Creates a note from typed text."""
    return _request("POST", "/documents", token, json={"title": title, "topic": topic, "content": content})


def upload_document(token, filename, file_bytes, topic, title=None):
    """Uploads a .txt or .md file as a note."""
    data = {"topic": topic}
    if title:
        data["title"] = title
    return _request("POST", "/documents/upload", token, files={"file": (filename, file_bytes)}, data=data)


def load_samples(token):
    """Adds the sample course notes to the account."""
    return _request("POST", "/documents/samples", token, timeout=120)


def update_document(token, document_id, **changes):
    """Updates a note's title, topic, or text."""
    return _request("PUT", f"/documents/{document_id}", token, json=changes)


def delete_document(token, document_id):
    """Deletes a note."""
    return _request("DELETE", f"/documents/{document_id}", token)


# --- Asking ---
def ask(token, question, topic=None):
    """Asks a question about the user's notes."""
    return _request("POST", "/ask", token, timeout=ASK_TIMEOUT, json={"question": question, "topic": topic})


def get_history(token):
    """Past questions and answers."""
    return _request("GET", "/history", token)


def clear_history(token):
    """Deletes all saved questions."""
    return _request("DELETE", "/history", token)


# --- Info ---
def get_stats(token):
    """Counts for the sidebar."""
    return _request("GET", "/stats", token)


def get_health():
    """Health of the API, database, ChromaDB, and Ollama. Returns None if the API is down."""
    try:
        return _request("GET", "/health", timeout=10)
    except ApiError:
        return None
