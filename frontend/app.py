import streamlit as st

from admin_page import render_admin_page
from api_client import (
    ApiError,
    SessionExpiredError,
    ask,
    cancel_action,
    confirm_action,
    delete_session,
    get_me,
    get_turns,
    list_sessions,
    list_tickets,
    login,
    logout,
    send_feedback,
)
from safe_text import plain

ADMIN_PAGE_ROLES = ("admin", "hr")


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


def render_sidebar(auth: dict, user: dict, sessions: list[dict], show_chats: bool) -> None:
    with st.sidebar:
        st.markdown(f"**{plain(user['full_name'])}**")
        st.caption(f"{plain(user['role'])} - {plain(user.get('department') or 'no department')}")
        if st.button("Log out"):
            logout(auth)
            st.session_state.clear()
            st.rerun()

        if user["role"] in ADMIN_PAGE_ROLES:
            st.divider()
            st.radio("Page", ["Chat", "Admin"], key="page", horizontal=True)

        if not show_chats:
            return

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

    st.session_state["proposal"] = None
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
    if result.get("proposal"):
        st.session_state["proposal"] = {**result["proposal"], "chat": result["session_id"]}
    st.rerun()


def show_flash() -> None:
    flash = st.session_state.pop("flash", None)
    if flash:
        kind, text = flash
        (st.success if kind == "success" else st.warning)(text)


def render_tickets(auth: dict) -> None:
    with st.sidebar:
        with st.expander("My tickets"):
            try:
                tickets = list_tickets(auth)
            except SessionExpiredError:
                raise
            except ApiError:
                st.caption("Tickets are unavailable right now.")
                return
            if not tickets:
                st.caption("No tickets yet.")
            for ticket in tickets:
                st.caption(f"{plain(ticket['title'][:40])} - {ticket['status']}")


def render_proposal(auth: dict) -> None:
    proposal = st.session_state.get("proposal")
    if not proposal or proposal.get("chat") != st.session_state["session_id"]:
        return

    with st.container(border=True):
        st.markdown("**Draft IT ticket. Nothing is created until you confirm.**")
        st.markdown(f"**Title:** {plain(proposal['title'])}")
        st.markdown(plain(proposal["description"]))
        create, dismiss = st.columns(2)

        if create.button("Create ticket", type="primary"):
            try:
                ticket = confirm_action(auth, proposal["action_id"])
            except SessionExpiredError:
                raise
            except ApiError as exc:
                st.session_state["flash"] = ("warning", exc.message)
            else:
                st.session_state["flash"] = ("success", f"Ticket created: {plain(ticket['title'])}")
            st.session_state["proposal"] = None
            st.rerun()

        if dismiss.button("Dismiss"):
            try:
                cancel_action(auth, proposal["action_id"])
            except SessionExpiredError:
                raise
            except ApiError:
                pass  # it may have expired already: dismissing locally is enough
            st.session_state["proposal"] = None
            st.rerun()


def render_app(auth: dict) -> None:
    try:
        user = get_me(auth)  # fresh from the server: a role change shows up immediately
    except SessionExpiredError:
        raise
    except ApiError as exc:
        st.error(exc.message)
        return
    st.session_state["user"] = user

    if user["role"] not in ADMIN_PAGE_ROLES:
        st.session_state["page"] = "Chat"
    on_admin_page = user["role"] in ADMIN_PAGE_ROLES and st.session_state.get("page") == "Admin"

    sessions = [] if on_admin_page else list_sessions(auth)
    render_sidebar(auth, user, sessions, show_chats=not on_admin_page)

    if on_admin_page:
        show_flash()
        render_admin_page(auth, user)
        return

    render_tickets(auth)
    st.title("Company Document Assistant")
    st.caption("Answers come only from documents your role may read, with their sources.")
    show_flash()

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
    render_proposal(auth)
    handle_question(auth)


def main() -> None:
    st.set_page_config(page_title="Company Document Assistant", layout="centered")
    st.session_state.setdefault("session_id", None)
    st.session_state.setdefault("confirm_delete", None)
    st.session_state.setdefault("page", "Chat")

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
    except ApiError as exc:
        st.error(exc.message)


main()
