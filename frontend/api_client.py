import os
import threading

import httpx

API_BASE_URL = os.environ.get("API_BASE_URL", "http://127.0.0.1:8000").rstrip("/")

# Answers can take a while (the model call), so the read timeout is generous.
_client = httpx.Client(timeout=httpx.Timeout(connect=5.0, read=120.0, write=10.0, pool=5.0))

_DEFAULT_MESSAGES = {
    401: "Please log in again.",
    404: "Not found.",
    409: "That cannot be done right now.",
    422: "That input was not accepted.",
    429: "Too many requests. Try again later.",
    503: "The assistant is temporarily unavailable. Please try again.",
}


class ApiError(Exception):
    """A failed API call. `message` is always safe to show to the user."""

    def __init__(self, status_code: int, message: str) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.message = message


class SessionExpiredError(ApiError):
    """The tokens are no longer valid: the user must log in again."""


def _message(response: httpx.Response) -> str:
    try:
        detail = response.json().get("detail")
    except (ValueError, AttributeError):
        detail = None
    if isinstance(detail, str):  
        return detail
    if isinstance(detail, list):  
        parts = []
        for item in detail[:3]:
            if isinstance(item, dict) and isinstance(item.get("msg"), str):
                location = item.get("loc") or []
                field = str(location[-1]) if location else ""
                parts.append(f"{field}: {item['msg']}" if field else item["msg"])
        if parts:
            return "; ".join(parts)
    return _DEFAULT_MESSAGES.get(response.status_code, "Something went wrong. Please try again.")


def _send(method: str, path: str, token: str | None = None, **kwargs) -> httpx.Response:
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    try:
        return _client.request(method, f"{API_BASE_URL}{path}", headers=headers, **kwargs)
    except httpx.HTTPError:
        raise ApiError(0, "Cannot reach the server. Please try again.") from None


def login(email: str, password: str) -> dict:
    response = _send("POST", "/auth/login", json={"email": email, "password": password})
    if response.status_code != 200:
        raise ApiError(response.status_code, _message(response))
    data = response.json()
    return {
        "access_token": data["access_token"],
        "refresh_token": data["refresh_token"],
        "lock": threading.Lock(),  # refresh tokens rotate: only one refresh at a time
    }


def _refresh(auth: dict, used_token: str) -> bool:
    with auth["lock"]:
        if auth["access_token"] != used_token:
            return True  # another call already refreshed while we waited
        response = _send("POST", "/auth/refresh", json={"refresh_token": auth["refresh_token"]})
        if response.status_code != 200:
            return False
        data = response.json()
        auth["access_token"] = data["access_token"]
        auth["refresh_token"] = data["refresh_token"]
        return True


def call(auth: dict, method: str, path: str, **kwargs) -> httpx.Response:
    """Call the API with the user's access token. On a 401, refresh once and retry."""
    used = auth["access_token"]
    response = _send(method, path, token=used, **kwargs)
    if response.status_code == 401 and _refresh(auth, used):
        response = _send(method, path, token=auth["access_token"], **kwargs)
    if response.status_code == 401:
        raise SessionExpiredError(401, "Your session expired. Please log in again.")
    if response.status_code >= 400:
        raise ApiError(response.status_code, _message(response))
    return response


def logout(auth: dict) -> None:
    try:
        _send("POST", "/auth/logout", json={"refresh_token": auth["refresh_token"]})
    except ApiError:
        pass  # logging out locally is enough if the server is unreachable


def get_me(auth: dict) -> dict:
    return call(auth, "GET", "/auth/me").json()


def list_sessions(auth: dict) -> list[dict]:
    return call(auth, "GET", "/chat/sessions", params={"limit": 30}).json()


def get_turns(auth: dict, session_id: str) -> list[dict]:
    return call(auth, "GET", f"/chat/sessions/{session_id}/turns").json()


def ask(auth: dict, question: str, session_id: str | None) -> dict:
    payload = {"question": question}
    if session_id:
        payload["session_id"] = session_id
    return call(auth, "POST", "/chat/ask", json=payload).json()


def delete_session(auth: dict, session_id: str) -> None:
    call(auth, "DELETE", f"/chat/sessions/{session_id}")


def send_feedback(auth: dict, turn_id: str, rating: int) -> None:
    call(auth, "POST", "/chat/feedback", json={"turn_id": turn_id, "rating": rating})

def confirm_action(auth: dict, action_id: str) -> dict:
    return call(auth, "POST", f"/actions/{action_id}/confirm").json()


def cancel_action(auth: dict, action_id: str) -> None:
    call(auth, "POST", f"/actions/{action_id}/cancel")


def list_tickets(auth: dict) -> list[dict]:
    return call(auth, "GET", "/tickets", params={"limit": 5}).json()


def list_documents(auth: dict) -> list[dict]:
    return call(auth, "GET", "/documents", params={"limit": 100}).json()


def my_uploads(auth: dict) -> list[dict]:
    return call(auth, "GET", "/documents/mine", params={"limit": 20}).json()


def upload_document(
    auth: dict,
    file_name: str,
    file_bytes: bytes,
    content_type: str,
    title: str,
    category: str,
    department: str,
    extra_roles: list[str],
) -> dict:
    data: dict = {"title": title, "category": category}
    if department:
        data["department"] = department
    if extra_roles:
        data["extra_roles"] = extra_roles
    files = {"file": (file_name, file_bytes, content_type)}
    return call(auth, "POST", "/documents/upload", data=data, files=files).json()


def delete_document(auth: dict, document_id: str) -> None:
    call(auth, "DELETE", f"/documents/{document_id}")


def list_users(auth: dict) -> list[dict]:
    return call(auth, "GET", "/admin/users", params={"limit": 100}).json()


def create_user(auth: dict, payload: dict) -> dict:
    return call(auth, "POST", "/admin/users", json=payload).json()


def update_user(auth: dict, user_id: str, payload: dict) -> dict:
    return call(auth, "PATCH", f"/admin/users/{user_id}", json=payload).json()


def list_audit_logs(auth: dict, limit: int, errors_only: bool) -> list[dict]:
    params = {"limit": limit, "errors_only": "true" if errors_only else "false"}
    return call(auth, "GET", "/admin/audit-logs", params=params).json()


def list_audit_events(auth: dict, limit: int) -> list[dict]:
    return call(auth, "GET", "/admin/audit-events", params={"limit": limit}).json()