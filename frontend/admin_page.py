import json

import streamlit as st

from api_client import (
    ApiError,
    SessionExpiredError,
    create_user,
    delete_document,
    list_audit_events,
    list_audit_logs,
    list_documents,
    list_users,
    my_uploads,
    update_user,
    upload_document,
)
from safe_text import plain

ROLES = ["employee", "manager", "hr", "executive", "admin"]
CATEGORIES = ["public", "department", "hr_confidential", "executive"]
NO_CHANGE = "(no change)"


def safe(action):
    """Run an API call. Returns (ok, result). Session expiry goes up to the main page."""
    try:
        return True, action()
    except SessionExpiredError:
        raise
    except ApiError as exc:
        st.error(plain(exc.message))
        return False, None


def flash(kind: str, text: str) -> None:
    st.session_state["flash"] = (kind, text)  # shown by show_flash() after the next rerun


def when(value: str | None) -> str:
    return (value or "")[:19].replace("T", " ")


# ---------------------------------------------------------------- documents
def documents_tab(auth: dict) -> None:
    st.subheader("Upload a document")
    with st.form("upload_form"):
        title = st.text_input("Title", max_chars=200)
        category = st.selectbox("Category", CATEGORIES)
        department = st.text_input(
            "Department (needed for the 'department' category, spelled exactly like users' departments)"
        )
        extra_roles = st.multiselect("Extra roles that may also read it (optional)", ROLES)
        file = st.file_uploader("PDF or DOCX, up to 5 MB", type=["pdf", "docx"])
        submitted = st.form_submit_button("Upload")

    if submitted:
        if file is None or not title.strip():
            st.warning("Choose a file and enter a title.")
        else:
            ok, _ = safe(
                lambda: upload_document(
                    auth,
                    file.name,
                    file.getvalue(),
                    file.type or "application/octet-stream",
                    title.strip(),
                    category,
                    department.strip(),
                    extra_roles,
                )
            )
            if ok:
                flash("success", f"Uploaded '{plain(title.strip())}'. It is processed in the background.")
                st.rerun()

    st.subheader("Your uploads")
    ok, uploads = safe(lambda: my_uploads(auth))
    if ok:
        if uploads:
            st.dataframe(
                [
                    {
                        "title": item["title"],
                        "category": item["category"],
                        "status": item["status"],
                        "problem": item["failure_reason"] or "",
                        "uploaded": when(item["created_at"]),
                    }
                    for item in uploads
                ],
                hide_index=True,
            )
        else:
            st.caption("You have not uploaded anything yet.")
    st.button("Refresh status")  # any click reruns the page

    st.subheader("Documents you can read")
    ok, documents = safe(lambda: list_documents(auth))
    if not ok:
        return
    if not documents:
        st.caption("No readable documents.")
        return
    st.dataframe(
        [
            {
                "title": doc["title"],
                "category": doc["category"],
                "department": doc["department"] or "",
                "roles": ", ".join(doc["allowed_roles"]),
                "status": doc["status"],
            }
            for doc in documents
        ],
        hide_index=True,
    )

    labels = {doc["id"]: f"{doc['title']} ({doc['category']})" for doc in documents}
    chosen = st.selectbox(
        "Delete a document",
        list(labels),
        format_func=lambda doc_id: labels[doc_id],
        index=None,
        placeholder="Choose a document",
    )
    if chosen is None:
        return
    if st.session_state.get("confirm_doc_delete") != chosen:
        if st.button("Delete this document"):
            st.session_state["confirm_doc_delete"] = chosen
            st.rerun()
        return

    st.warning(f"Delete '{plain(labels[chosen])}' and all of its chunks? This cannot be undone.")
    yes, cancel = st.columns(2)
    if yes.button("Yes, delete"):
        ok, _ = safe(lambda: delete_document(auth, chosen))
        if ok:
            st.session_state["confirm_doc_delete"] = None
            flash("success", "Document deleted.")
            st.rerun()
    if cancel.button("Cancel"):
        st.session_state["confirm_doc_delete"] = None
        st.rerun()


# -------------------------------------------------------------------- users
def users_tab(auth: dict, me: dict) -> None:
    ok, users = safe(lambda: list_users(auth))
    if not ok:
        return

    st.subheader("Users")
    st.dataframe(
        [
            {
                "email": user["email"],
                "name": user["full_name"],
                "role": user["role"],
                "department": user["department"] or "",
                "active": user["is_active"],
            }
            for user in users
        ],
        hide_index=True,
    )

    st.subheader("Create a user")
    with st.form("create_user_form", clear_on_submit=True):
        email = st.text_input("Email")
        full_name = st.text_input("Full name")
        password = st.text_input("Temporary password (at least 12 characters)", type="password")
        role = st.selectbox("Role", ROLES)
        department = st.text_input("Department (optional)")
        submitted = st.form_submit_button("Create user")
    if submitted:
        payload = {
            "email": email.strip(),
            "full_name": full_name.strip(),
            "password": password,
            "role": role,
        }
        if department.strip():
            payload["department"] = department.strip()
        ok, _ = safe(lambda: create_user(auth, payload))
        if ok:
            flash("success", f"Created {plain(payload['email'])} as {role}.")
            st.rerun()

    st.subheader("Change a user")
    others = {user["id"]: user for user in users if user["id"] != me["id"]}  # you cannot edit yourself
    chosen = st.selectbox(
        "User",
        list(others),
        format_func=lambda user_id: (
            f"{others[user_id]['email']} "
            f"({others[user_id]['role']}, {others[user_id]['department'] or 'no department'})"
        ),
        index=None,
        placeholder="Choose a user",
    )
    if chosen is None:
        return
    with st.form("update_user_form"):
        new_role = st.selectbox("New role", [NO_CHANGE] + ROLES)
        new_department = st.text_input("New department (leave empty for no change)")
        clear_department = st.checkbox("Remove the department instead")
        status = st.selectbox("Account status", [NO_CHANGE, "Active", "Deactivated"])
        saved = st.form_submit_button("Save changes")
    if saved:
        payload: dict = {}
        if new_role != NO_CHANGE:
            payload["role"] = new_role
        if clear_department:
            payload["department"] = None
        elif new_department.strip():
            payload["department"] = new_department.strip()
        if status != NO_CHANGE:
            payload["is_active"] = status == "Active"
        if not payload:
            st.warning("Nothing to change.")
        else:
            ok, _ = safe(lambda: update_user(auth, chosen, payload))
            if ok:
                flash("success", f"Updated {plain(others[chosen]['email'])}. It applies on their next request.")
                st.rerun()


# -------------------------------------------------------------------- audit
def audit_tab(auth: dict) -> None:
    ok, users = safe(lambda: list_users(auth))
    emails = {user["id"]: user["email"] for user in users} if ok else {}

    st.subheader("Recent questions")
    st.caption("Numbers only. The question and answer text are never stored in the audit log.")
    left, right = st.columns(2)
    errors_only = left.checkbox("Only failed requests")
    limit = right.selectbox("Rows", [20, 50, 100], index=0)

    ok, logs = safe(lambda: list_audit_logs(auth, limit, errors_only))
    if ok:
        answered = sum(1 for row in logs if row["answered"])
        errors = sum(1 for row in logs if row["error_code"])
        first, second, third = st.columns(3)
        first.metric("Answered from documents", answered)
        second.metric("Not answered", len(logs) - answered - errors)
        third.metric("Errors", errors)
        if logs:
            st.dataframe(
                [
                    {
                        "when (UTC)": when(row["created_at"]),
                        "user": emails.get(row["user_id"], "(deleted user)"),
                        "answered": row["answered"],
                        "error": row["error_code"] or "",
                        "chunks": row["chunk_count"],
                        "tokens": row["tokens_in"] + row["tokens_out"],
                        "latency ms": row["latency_ms"],
                        "cost USD": row["cost_usd"],
                    }
                    for row in logs
                ],
                hide_index=True,
            )
        else:
            st.caption("Nothing to show.")

    st.subheader("Admin events")
    ok, events = safe(lambda: list_audit_events(auth, limit))
    if ok:
        if events:
            st.dataframe(
                [
                    {
                        "when (UTC)": when(event["created_at"]),
                        "who": emails.get(event["actor_user_id"], "(deleted user)"),
                        "action": event["action"],
                        "target": event["target_id"] or "",
                        "details": json.dumps(event["details"]) if event["details"] else "",
                    }
                    for event in events
                ],
                hide_index=True,
            )
        else:
            st.caption("No events yet.")


# --------------------------------------------------------------------- page
def render_admin_page(auth: dict, user: dict) -> None:
    st.title("Admin")
    st.caption("The server checks your role again on every action.")
    if user["role"] == "admin":
        documents, users, audit = st.tabs(["Documents", "Users", "Audit"])
        with documents:
            documents_tab(auth)
        with users:
            users_tab(auth, user)
        with audit:
            audit_tab(auth)
    else:  # hr: documents only
        documents_tab(auth)