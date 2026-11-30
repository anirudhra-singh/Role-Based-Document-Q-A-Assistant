from fastapi import Request
from fastapi.responses import JSONResponse

from app.core.config import get_settings

UPLOAD_PATH = "/documents/upload"
DEFAULT_MAX_BODY_BYTES = 1 * 1024 * 1024  # normal JSON requests
MULTIPART_OVERHEAD_BYTES = 1 * 1024 * 1024  # boundaries and form fields around the file


async def limit_request_size(request: Request, call_next):
    if request.method in {"POST", "PUT", "PATCH"}:
        limit = DEFAULT_MAX_BODY_BYTES
        if request.url.path == UPLOAD_PATH:
            limit = get_settings().max_upload_mb * 1024 * 1024 + MULTIPART_OVERHEAD_BYTES

        length = request.headers.get("content-length")
        if length is None:
            if "chunked" in request.headers.get("transfer-encoding", "").lower():
                return JSONResponse(status_code=411, content={"detail": "Content-Length required"})
        elif not length.isdigit() or int(length) > limit:
            return JSONResponse(status_code=413, content={"detail": "Request too large"})

    return await call_next(request)