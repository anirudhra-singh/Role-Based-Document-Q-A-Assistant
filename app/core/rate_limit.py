import jwt
from fastapi import Request
from fastapi.responses import JSONResponse
from slowapi import Limiter
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address

from app.core.config import get_settings
from app.core.security import decode_access_token

LOGIN_LIMIT = "5/minute"
REFRESH_LIMIT = "10/minute"
ASK_LIMIT = "10/minute"
FEEDBACK_LIMIT = "30/minute"
ACTION_LIMIT = "10/minute"

limiter = Limiter(key_func=get_remote_address, enabled=get_settings().rate_limit_enabled)


def user_or_ip_key(request: Request) -> str:
    scheme, _, token = request.headers.get("authorization", "").partition(" ")
    if scheme.lower() == "bearer" and token:
        try:
            return f"user:{decode_access_token(token)['sub']}"
        except jwt.InvalidTokenError:
            pass
    return f"ip:{get_remote_address(request)}"


def rate_limit_handler(request: Request, exc: RateLimitExceeded) -> JSONResponse:
    return JSONResponse(
        status_code=429,
        content={"detail": "Too many requests. Try again later."},
        headers={"Retry-After": "60"},
    )


