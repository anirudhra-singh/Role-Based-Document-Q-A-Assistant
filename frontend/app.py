import re

import streamlit as st

from api_client import (
    ApiError,
    SessionExpiredError,
    ask,
    delete_session,
    get_me,
    get_turns,
    list_sessions,
    login,
    logout,
    send_feedback,
)

_MARKDOWN_SPECIALS = re.compile(r"([\\`*_{}\[\]()#+\-.!|>~$<])")


def plain(text: str) -> str:
    """Show text literally. Escaping markdown stops links, images and formatting from being
    interpreted. An image URL in a model answer would make the browser contact another site."""
    return _MARKDOWN_SPECIALS.sub(r"\\\1", text)


def format_source(citation: dict) -> str:
    title = plain(citation["document_title"])
    page = citation.get("page_number")
    return f"{title}, page {page}" if page is not None else title


def save_feedback(turn_id: str) -> None:
    value = st.session_state.get(f"fb_{turn_id}")
    if value is None:
        return  # the rating was cleared: the API has no "remove rating"
    try:
        send_feedback(st.session_state["auth"], turn_id, 1 if value == 1 else -1)
    except ApiError as exc:
        st.toast(exc.message)


def show_login() -> None:
    st.title("Company Document Assistant")
    st.caption("Ask questions about company documents. You only get answers from documents your role may read.")
    notice = st.session_state.pop("notice", None)
    if notice:
        st.info(notice)

    with st.form("login"):
        email = st.text_input("Email")
        password = st.text_input("Password", type="password")
        submitted = st.form_submit_button("Log in")

    if submitted:
        try:
            auth = login(email.strip(), password)
            st.session_state["auth"] = auth
            st.session_state["user"] = get_me(auth)
        except ApiError as exc:
            st.session_state.pop("auth", None)
            st.error(exc.message)
        else:
            st.rerun()


def render_sidebar(auth: dict, user: dict, sessions: list[dict]) -> None:
    with st.sidebar:
        st.markdown(f"**{plain(user['full_name'])}**")
        st.caption(f"{plain(user['role'])} - {plain(user.get('department') or 'no department')}")
        if st.button("Log out"):
            logout(auth)
            st.session_state.clear()
            st.rerun()

        st.divider()
        if st.button("New chat", type="primary"):
            st.session_state["session_id"] = None
            st.session_state["confirm_delete"] = None
            st.rerun()

        st.subheader("Your chats")
        if not sessions:
            st.caption("No chats yet.")
        for item in sessions:
            is_current = item["id"] == st.session_state["session_id"]
            if st.button(
                plain(item["title"][:40]),
                key=f"open_{item['id']}",
                type="primary" if is_current else "secondary",
            ):
                st.session_state["session_id"] = item["id"]
                st.session_state["confirm_delete"] = None
                st.rerun()


def render_delete_controls(auth: dict, session_id: str) -> None:
    if st.session_state["confirm_delete"] != session_id:
        if st.button("Delete this chat"):
            st.session_state["confirm_delete"] = session_id
            st.rerun()
        return

    st.warning("Delete this chat and its ratings? This cannot be undone.")
    yes, cancel = st.columns(2)
    if yes.button("Yes, delete"):
        try:
            delete_session(auth, session_id)
        except SessionExpiredError:
            raise
        except ApiError as exc:
            st.error(exc.message)
            return
        st.session_state["session_id"] = None
        st.session_state["confirm_delete"] = None
        st.rerun()
    if cancel.button("Cancel"):
        st.session_state["confirm_delete"] = None
        st.rerun()


def render_turn(turn: dict) -> None:
    with st.chat_message("user"):
        st.markdown(plain(turn["question"]))
    with st.chat_message("assistant"):
        st.markdown(plain(turn["answer"]))
        sources = [format_source(c) for c in turn["citations"]]
        if sources:
            st.caption("Sources: " + "; ".join(sources))
        st.feedback(
            "thumbs",
            key=f"fb_{turn['id']}",
            on_change=save_feedback,
            args=(turn["id"],),
        )


def handle_question(auth: dict) -> None:
    question = st.chat_input("Ask a question about company documents", max_chars=300)
    if not question:
        return

    with st.chat_message("user"):
        st.markdown(plain(question))
    with st.chat_message("assistant"):
        with st.spinner("Searching the documents. This can take up to a minute..."):
            try:
                result = ask(auth, question, st.session_state["session_id"])
            except SessionExpiredError:
                raise
            except ApiError as exc:
                st.error(exc.message)
                return
    st.session_state["session_id"] = result["session_id"]
    st.rerun()  # reload from the server, so every turn has its id for ratings


def render_app(auth: dict) -> None:
    user = st.session_state["user"]
    render_sidebar(auth, user, list_sessions(auth))

    st.title("Company Document Assistant")
    st.caption("Answers come only from documents your role may read, with their sources.")

    session_id = st.session_state["session_id"]
    turns: list[dict] = []
    if session_id:
        try:
            turns = get_turns(auth, session_id)
        except SessionExpiredError:
            raise
        except ApiError as exc:
            if exc.status_code == 404:
                st.session_state["session_id"] = None
                session_id = None
                st.warning("That chat is no longer available.")
            else:
                st.error(exc.message)
                return

    if session_id:
        render_delete_controls(auth, session_id)
    if not turns:
        st.info("Ask a question to get started, for example: How many days of annual leave do I get?")
    for turn in turns:
        render_turn(turn)
    handle_question(auth)


def main() -> None:
    st.set_page_config(page_title="Company Document Assistant", layout="centered")
    st.session_state.setdefault("session_id", None)
    st.session_state.setdefault("confirm_delete", None)

    auth = st.session_state.get("auth")
    if auth is None:
        show_login()
        return
    try:
        render_app(auth)
    except SessionExpiredError:
        st.session_state.clear()
        st.session_state["notice"] = "Your session expired. Please log in again."
        st.rerun()


main()