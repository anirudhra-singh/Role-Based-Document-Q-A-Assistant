from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from slowapi.errors import RateLimitExceeded

from app.core.config import get_settings
from app.core.middleware import limit_request_size
from app.core.rate_limit import limiter, rate_limit_handler
from app.routes import admin_routes, auth_routes, document_routes, health_routes
from app.routes import admin_routes, auth_routes, chat_routes, document_routes, health_routes

settings = get_settings()

app = FastAPI(
    title=settings.app_name,
    debug=settings.debug,
    docs_url=None if settings.is_production else "/docs",
    redoc_url=None,
    openapi_url=None if settings.is_production else "/openapi.json",
)

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, rate_limit_handler)
app.middleware("http")(limit_request_size)


@app.exception_handler(RequestValidationError)
async def validation_error_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    # FastAPI's default 422 echoes the submitted values back, which would include passwords.
    errors = [{"loc": e["loc"], "msg": e["msg"], "type": e["type"]} for e in exc.errors()]
    return JSONResponse(status_code=422, content={"detail": errors})


app.include_router(health_routes.router)
app.include_router(auth_routes.router)
app.include_router(admin_routes.router)
app.include_router(document_routes.router)

app.include_router(chat_routes.router)