"""Study Buddy - Streamlit frontend.

Log in, add your course notes, and ask questions about them.
All API calls go through api_client.py.
"""

import streamlit as st

import api_client
from api_client import ApiError

st.set_page_config(page_title="Study Buddy", layout="wide")

TOPICS = ["General", "Python", "Databases", "APIs", "Frontend", "AI", "DevOps"]
CONFIDENCE_LABELS = {"high": "High confidence", "medium": "Medium confidence", "low": "Low confidence"}

if "token" not in st.session_state:
    st.session_state.token = None
if "username" not in st.session_state:
    st.session_state.username = None
if "messages" not in st.session_state:
    st.session_state.messages = []


def logout():
    """Clears the session and returns to the login screen."""
    st.session_state.token = None
    st.session_state.username = None
    st.session_state.messages = []


def handle_error(error):
    """Shows an API error. A 401 means the token expired, so the user is logged out."""
    if error.status == 401:
        logout()
        st.warning(error.message)
        st.rerun()
    st.error(error.message)


def show_sources(sources):
    """Lists the notes an answer came from."""
    if not sources:
        return
    with st.expander(f"Sources ({len(sources)})"):
        for source in sources:
            st.markdown(f"**{source['title']}** ({source['topic']}) - distance {source['distance']:.3f}")
            preview = source["text"].replace("#", "").strip()
            st.caption(preview[:300] + ("..." if len(preview) > 300 else ""))


# ---------- Login screen ----------
def login_page():
    st.title("Study Buddy")
    st.write("Ask questions about your own course notes and get answers that cite where they came from.")

    health = api_client.get_health()
    if health is None:
        st.error("Can't reach the Study Buddy API. Start the backend and refresh this page.")

    login_tab, register_tab = st.tabs(["Log in", "Create account"])

    with login_tab:
        with st.form("login_form"):
            username = st.text_input("Username")
            password = st.text_input("Password", type="password")
            submitted = st.form_submit_button("Log in")
        if submitted:
            if not username or not password:
                st.error("Please enter your username and password.")
            else:
                try:
                    st.session_state.token = api_client.login(username, password)
                    st.session_state.username = username
                    st.rerun()
                except ApiError as error:
                    st.error(error.message)

    with register_tab:
        with st.form("register_form"):
            new_username = st.text_input("Username", help="3-50 characters: letters, numbers, _ . -")
            new_password = st.text_input("Password", type="password", help="At least 8 characters")
            confirm = st.text_input("Confirm password", type="password")
            created = st.form_submit_button("Create account")
        if created:
            if new_password != confirm:
                st.error("The passwords don't match.")
            else:
                try:
                    api_client.register(new_username, new_password)
                    st.session_state.token = api_client.login(new_username, new_password)
                    st.session_state.username = new_username
                    st.rerun()
                except ApiError as error:
                    st.error(error.message)


# ---------- Sidebar ----------
def sidebar():
    """Shows the user, their stats, system health, and the topic filter. Returns the chosen topic."""
    token = st.session_state.token
    with st.sidebar:
        st.header("Study Buddy")
        st.write(f"Logged in as **{st.session_state.username}**")
        st.button("Log out", on_click=logout)

        st.divider()
        try:
            stats = api_client.get_stats(token)
        except ApiError as error:
            handle_error(error)
            stats = {"document_count": 0, "chunk_count": 0, "question_count": 0, "topics": []}
        col1, col2 = st.columns(2)
        col1.metric("Notes", stats["document_count"])
        col2.metric("Questions", stats["question_count"])
        st.caption(f"{stats['chunk_count']} searchable chunks")

        topic = st.selectbox("Search in topic", ["All topics"] + stats["topics"])

        st.divider()
        st.subheader("System status")
        health = api_client.get_health()
        if health is None:
            st.error("API: offline")
        else:
            st.write(f"Database: {'ok' if health['database'] else 'error'}")
            st.write(f"ChromaDB: {'ok' if health['chromadb'] else 'error'}")
            if health["ollama"] != "connected":
                st.write("Ollama: offline")
            elif not health["model_available"]:
                st.write(f"Ollama: running, but {health['model']} isn't downloaded")
            else:
                st.write(f"Ollama: ok ({health['model']})")
    return None if topic == "All topics" else topic


# ---------- Chat tab ----------
def chat_tab(topic):
    token = st.session_state.token
    if topic:
        st.caption(f"Searching only your {topic} notes.")

    for message in st.session_state.messages:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])
            if message["role"] == "assistant":
                if message.get("confidence"):
                    st.caption(CONFIDENCE_LABELS.get(message["confidence"], message["confidence"]))
                show_sources(message.get("sources", []))

    question = st.chat_input("Ask a question about your notes")
    if not question:
        return
    if not question.strip():
        st.warning("Please type a question first.")
        return

    st.session_state.messages.append({"role": "user", "content": question})
    with st.chat_message("user"):
        st.markdown(question)

    with st.chat_message("assistant"):
        with st.spinner("Searching your notes..."):
            try:
                result = api_client.ask(token, question, topic)
            except ApiError as error:
                if error.status == 401:
                    handle_error(error)
                st.error(error.message)
                st.session_state.messages.pop()  # let the user ask again
                return
        st.markdown(result["answer"])
        st.caption(CONFIDENCE_LABELS.get(result["confidence"], result["confidence"]))
        show_sources(result["sources"])

    st.session_state.messages.append({
        "role": "assistant",
        "content": result["answer"],
        "confidence": result["confidence"],
        "sources": result["sources"],
    })


# ---------- My Notes tab ----------
def notes_tab(topic):
    token = st.session_state.token

    with st.expander("Add notes", expanded=False):
        upload_col, paste_col = st.columns(2)

        with upload_col:
            st.subheader("Upload a file")
            uploaded = st.file_uploader("A .txt or .md file", type=["txt", "md"])
            upload_topic = st.selectbox("Topic", TOPICS, key="upload_topic")
            if st.button("Upload", disabled=uploaded is None):
                try:
                    note = api_client.upload_document(token, uploaded.name, uploaded.getvalue(), upload_topic)
                    st.toast(f"Added '{note['title']}' ({note['chunk_count']} chunks)")
                    st.rerun()
                except ApiError as error:
                    handle_error(error)

        with paste_col:
            st.subheader("Paste text")
            with st.form("paste_form", clear_on_submit=True):
                title = st.text_input("Title")
                paste_topic = st.selectbox("Topic", TOPICS, key="paste_topic")
                content = st.text_area("Notes", height=150)
                saved = st.form_submit_button("Save note")
            if saved:
                try:
                    note = api_client.create_document(token, title, paste_topic, content)
                    st.toast(f"Added '{note['title']}' ({note['chunk_count']} chunks)")
                    st.rerun()
                except ApiError as error:
                    handle_error(error)

        st.divider()
        st.write("No notes yet? Load the sample course notes (Python, SQL, APIs, Docker, and more).")
        if st.button("Load sample notes"):
            with st.spinner("Adding sample notes..."):
                try:
                    result = api_client.load_samples(token)
                    st.toast(f"Added {result['added']} notes, skipped {result['skipped']} you already had")
                    st.rerun()
                except ApiError as error:
                    handle_error(error)

    try:
        documents = api_client.list_documents(token, topic)
    except ApiError as error:
        handle_error(error)
        return

    if not documents:
        st.info("You don't have any notes here yet. Add some above.")
        return

    st.write(f"{len(documents)} note(s)" + (f" in {topic}" if topic else ""))
    for doc in documents:
        with st.expander(f"{doc['title']}  -  {doc['topic']}  ({doc['chunk_count']} chunks)"):
            edit_note(doc)


def edit_note(doc):
    """Edit and delete controls for one note."""
    token = st.session_state.token
    try:
        detail = api_client.get_document(token, doc["id"])
    except ApiError as error:
        handle_error(error)
        return

    with st.form(f"edit_{doc['id']}"):
        title = st.text_input("Title", value=detail["title"])
        topic_index = TOPICS.index(detail["topic"]) if detail["topic"] in TOPICS else 0
        topic = st.selectbox("Topic", TOPICS, index=topic_index)
        content = st.text_area("Notes", value=detail["content"], height=200)
        save_col, delete_col = st.columns(2)
        save = save_col.form_submit_button("Save changes")
        delete = delete_col.form_submit_button("Delete note")

    if save:
        try:
            api_client.update_document(token, doc["id"], title=title, topic=topic, content=content)
            st.toast("Note updated")
            st.rerun()
        except ApiError as error:
            handle_error(error)
    if delete:
        try:
            api_client.delete_document(token, doc["id"])
            st.toast(f"Deleted '{doc['title']}'")
            st.rerun()
        except ApiError as error:
            handle_error(error)


# ---------- History tab ----------
def history_tab():
    token = st.session_state.token
    try:
        history = api_client.get_history(token)
    except ApiError as error:
        handle_error(error)
        return

    if not history:
        st.info("Questions you ask will show up here.")
        return

    if st.button("Clear history"):
        try:
            api_client.clear_history(token)
            st.session_state.messages = []
            st.toast("History cleared")
            st.rerun()
        except ApiError as error:
            handle_error(error)

    for item in history:
        asked = item["created_at"][:16].replace("T", " ")
        with st.expander(f"{item['question']}  ({asked})"):
            st.markdown(item["answer"])
            st.caption(CONFIDENCE_LABELS.get(item["confidence"], item["confidence"]))
            if item["sources"]:
                st.caption("Sources: " + ", ".join(item["sources"]))


# ---------- Main ----------
if st.session_state.token is None:
    login_page()
else:
    chosen_topic = sidebar()
    st.title("Study Buddy")
    chat, notes, history = st.tabs(["Chat", "My Notes", "History"])
    with chat:
        chat_tab(chosen_topic)
    with notes:
        notes_tab(chosen_topic)
    with history:
        history_tab()
