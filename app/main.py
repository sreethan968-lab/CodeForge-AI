"""FastAPI application entrypoint."""

from collections import deque
from contextlib import asynccontextmanager
from hashlib import sha256
import hmac
import time
from urllib.parse import urlsplit

from fastapi import FastAPI
from fastapi import HTTPException, Response
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.trustedhost import TrustedHostMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send
from pydantic import BaseModel, Field

from app.api.routes import router
from app.api.evaluation import router as evaluation_router
from app.api.phase63 import router as phase63_router
from app.api.mcp import router as mcp_router
from app.api.repositories import router as repository_router
from app.api.repository_files import router as file_router
from app.core.config import settings
from app.core.database import initialize_database


PRODUCTION = settings.app_env in {"prod", "production"}
PUBLIC_PATHS = {"/", "/health", "/ready", "/auth/session"}
AI_PATHS = (
    "/assistant/query",
    "/workflow/draft",
    "/rag/query",
    "/semantic-search",
    "/embeddings/index",
)
AUTH_COOKIE_NAME = "codeforge_auth"


class ApiSessionRequest(BaseModel):
    token: str = Field(min_length=1, max_length=512)


def validate_production_settings() -> None:
    if not PRODUCTION:
        return
    if len(settings.api_token) < 32:
        raise RuntimeError(
            "Production requires CODEFORGE_API_TOKEN with at least 32 characters."
        )
    if not settings.trusted_hosts or any(
        host == "*" or "/" in host for host in settings.trusted_hosts
    ):
        raise RuntimeError(
            "Production requires exact hostnames in TRUSTED_HOSTS."
        )
    if not settings.cors_origins:
        raise RuntimeError("Production requires explicit CORS_ORIGINS.")
    for origin in settings.cors_origins:
        parsed = urlsplit(origin)
        if (
            parsed.scheme != "https"
            or not parsed.hostname
            or parsed.username is not None
            or parsed.password is not None
            or parsed.path not in {"", "/"}
            or parsed.query
            or parsed.fragment
        ):
            raise RuntimeError(
                "Production CORS_ORIGINS must contain exact HTTPS origins."
            )
    for name, value in (
        ("MAX_REQUEST_BYTES", settings.max_request_bytes),
        ("MAX_REPOSITORIES", settings.max_repositories),
        ("MAX_REPOSITORY_SIZE_MB", settings.max_repository_size_mb),
        ("MAX_REPOSITORY_FILES", settings.max_repository_files),
        (
            "MAX_EMBEDDING_CHUNKS_PER_REQUEST",
            settings.max_embedding_chunks_per_request,
        ),
        ("MAX_EMBEDDING_CHARS", settings.max_embedding_chars),
        ("IMPORT_TIMEOUT_SECONDS", settings.import_timeout_seconds),
        ("IMPORT_LIMIT_PER_HOUR", settings.import_limit_per_hour),
        (
            "AUTH_LIMIT_PER_15_MINUTES",
            settings.auth_limit_per_15_minutes,
        ),
        ("AI_LIMIT_PER_MINUTE", settings.ai_limit_per_minute),
        ("REQUEST_LIMIT_PER_MINUTE", settings.request_limit_per_minute),
    ):
        if value <= 0:
            raise RuntimeError(f"{name} must be a positive integer.")
    if not 1 <= settings.provider_request_timeout_seconds <= 60:
        raise RuntimeError(
            "PROVIDER_REQUEST_TIMEOUT_SECONDS must be between 1 and 60."
        )
    if not 1 <= settings.embedding_request_timeout_seconds <= 60:
        raise RuntimeError(
            "EMBEDDING_REQUEST_TIMEOUT_SECONDS must be between 1 and 60."
        )


def _authorized(request: Request) -> bool:
    authorization = request.headers.get("Authorization", "")
    scheme, _, credentials = authorization.partition(" ")
    expected = settings.api_token.encode("utf-8")
    bearer_valid = bool(
        settings.api_token
        and scheme.lower() == "bearer"
        and hmac.compare_digest(credentials.encode("utf-8"), expected)
    )
    cookie = request.cookies.get(AUTH_COOKIE_NAME, "")
    cookie_valid = bool(
        settings.api_token
        and hmac.compare_digest(cookie.encode("utf-8"), expected)
    )
    return bearer_valid or cookie_valid


class ApiTokenMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(
        self,
        scope: Scope,
        receive: Receive,
        send: Send,
    ) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        request = Request(scope, receive)
        if (
            not settings.api_token
            or request.method == "OPTIONS"
            or request.url.path in PUBLIC_PATHS
        ):
            await self.app(scope, receive, send)
            return
        origin = request.headers.get("Origin")
        if (
            request.method not in {"GET", "HEAD"}
            and request.cookies.get(AUTH_COOKIE_NAME)
            and origin
            and origin not in settings.cors_origins
        ):
            response = JSONResponse(
                status_code=403,
                content={"detail": "Request origin is not allowed."},
            )
            await response(scope, receive, send)
            return
        if _authorized(request):
            await self.app(scope, receive, send)
            return
        response = JSONResponse(
            status_code=401,
            content={"detail": "Invalid or missing API credentials."},
            headers={"WWW-Authenticate": "Bearer"},
        )
        await response(scope, receive, send)


class RequestSizeLimitMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(
        self,
        scope: Scope,
        receive: Receive,
        send: Send,
    ) -> None:
        if scope["type"] != "http" or scope["method"] in {"GET", "HEAD", "OPTIONS"}:
            await self.app(scope, receive, send)
            return

        headers = dict(scope.get("headers", []))
        content_length = headers.get(b"content-length")
        if content_length:
            try:
                declared_size = int(content_length)
            except ValueError:
                await JSONResponse(
                    {"detail": "Invalid Content-Length."},
                    status_code=400,
                )(
                    scope,
                    receive,
                    send,
                )
                return
            if declared_size > settings.max_request_bytes:
                await JSONResponse(
                    {"detail": "Request body is too large."},
                    status_code=413,
                )(
                    scope,
                    receive,
                    send,
                )
                return

        buffered: deque[Message] = deque()
        received_size = 0
        while True:
            message = await receive()
            if message["type"] != "http.request":
                buffered.append(message)
                break
            received_size += len(message.get("body", b""))
            if received_size > settings.max_request_bytes:
                await JSONResponse(
                    {"detail": "Request body is too large."},
                    status_code=413,
                )(
                    scope,
                    receive,
                    send,
                )
                return
            buffered.append(message)
            if not message.get("more_body", False):
                break

        async def replay_receive() -> Message:
            if buffered:
                return buffered.popleft()
            return await receive()

        await self.app(scope, replay_receive, send)


class RateLimitMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app
        self.requests: dict[str, deque[float]] = {}
        self.last_prune = 0.0

    @staticmethod
    def _bucket(path: str, method: str) -> tuple[str, int, float]:
        if method == "POST" and path == "/auth/session":
            return "auth", settings.auth_limit_per_15_minutes, 900.0
        if method == "POST" and path == "/repositories/import":
            return "import", settings.import_limit_per_hour, 3600.0
        if method == "POST" and any(path.endswith(suffix) for suffix in AI_PATHS):
            return "ai", settings.ai_limit_per_minute, 60.0
        return "general", settings.request_limit_per_minute, 60.0

    async def __call__(
        self,
        scope: Scope,
        receive: Receive,
        send: Send,
    ) -> None:
        if scope["type"] != "http" or scope["method"] == "OPTIONS":
            await self.app(scope, receive, send)
            return

        request = Request(scope, receive)
        path = request.url.path
        if path.startswith("/assets/") and request.method == "GET":
            await self.app(scope, receive, send)
            return

        bucket, limit, window = self._bucket(path, request.method)
        client = scope.get("client")
        remote = str(client[0]) if client else "unknown"
        principal = (
            sha256(settings.api_token.encode("utf-8")).hexdigest()
            if settings.api_token and _authorized(request)
            else remote
        )
        key = f"{principal}:{bucket}"
        now = time.monotonic()
        queue = self.requests.setdefault(key, deque())
        while queue and now - queue[0] >= window:
            queue.popleft()
        if len(queue) >= limit:
            response = JSONResponse(
                status_code=429,
                content={"detail": "Request rate limit exceeded."},
                headers={"Retry-After": str(max(1, int(window - (now - queue[0]))))},
            )
            await response(scope, receive, send)
            return

        queue.append(now)
        if now - self.last_prune >= 60:
            self.last_prune = now
            for existing_key, existing_queue in list(self.requests.items()):
                while existing_queue and now - existing_queue[0] >= 3600:
                    existing_queue.popleft()
                if not existing_queue:
                    self.requests.pop(existing_key, None)
            while len(self.requests) > 10_000:
                self.requests.pop(next(iter(self.requests)))

        await self.app(scope, receive, send)


class ApiPrefixMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(
        self,
        scope: Scope,
        receive: Receive,
        send: Send,
    ) -> None:
        if scope["type"] == "http" and scope["path"].startswith("/api"):
            path = scope["path"]
            if path == "/api" or path.startswith("/api/"):
                scope = dict(scope)
                scope["path"] = path[4:] or "/"
                scope["raw_path"] = scope["path"].encode("utf-8")
        await self.app(scope, receive, send)


class SecurityHeadersMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(
        self,
        scope: Scope,
        receive: Receive,
        send: Send,
    ) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        async def secure_send(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers = list(message.get("headers", []))
                headers.extend([
                    (b"x-content-type-options", b"nosniff"),
                    (b"x-frame-options", b"DENY"),
                    (b"referrer-policy", b"strict-origin-when-cross-origin"),
                    (
                        b"content-security-policy",
                        b"default-src 'self'; script-src 'self'; "
                        b"style-src 'self' 'unsafe-inline'; font-src 'self' data:; "
                        b"img-src 'self' data:; connect-src 'self'; object-src 'none'; "
                        b"base-uri 'self'; frame-ancestors 'none'; form-action 'self'",
                    ),
                ])
                if PRODUCTION:
                    headers.append(
                        (b"strict-transport-security", b"max-age=31536000")
                    )
                message = {**message, "headers": headers}
            await send(message)

        await self.app(scope, receive, secure_send)


@asynccontextmanager
async def lifespan(app: FastAPI):
    validate_production_settings()
    initialize_database()
    yield


def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        lifespan=lifespan,
        docs_url=None if PRODUCTION else "/docs",
        redoc_url=None if PRODUCTION else "/redoc",
        openapi_url=None if PRODUCTION else "/openapi.json",
    )

    app.include_router(router)
    app.include_router(evaluation_router)
    app.include_router(phase63_router)
    app.include_router(mcp_router)
    app.include_router(repository_router)
    app.include_router(file_router)

    @app.post("/auth/session")
    def create_api_session(request: ApiSessionRequest) -> Response:
        if not settings.api_token:
            raise HTTPException(
                503,
                "API token authentication is not enabled on this service.",
            )
        if not hmac.compare_digest(
            request.token.encode("utf-8"),
            settings.api_token.encode("utf-8"),
        ):
            raise HTTPException(401, "Invalid API token.")
        response = Response(status_code=204)
        response.set_cookie(
            AUTH_COOKIE_NAME,
            settings.api_token,
            max_age=43_200,
            path="/",
            secure=PRODUCTION,
            httponly=True,
            samesite="none" if PRODUCTION else "strict",
        )
        return response

    @app.delete("/auth/session")
    def delete_api_session() -> Response:
        response = Response(status_code=204)
        response.delete_cookie(
            AUTH_COOKIE_NAME,
            path="/",
            secure=PRODUCTION,
            httponly=True,
            samesite="none" if PRODUCTION else "strict",
        )
        return response

    app.add_middleware(ApiTokenMiddleware)
    app.add_middleware(RequestSizeLimitMiddleware)
    app.add_middleware(RateLimitMiddleware)
    app.add_middleware(
        TrustedHostMiddleware,
        allowed_hosts=list(settings.trusted_hosts) if PRODUCTION else ["*"],
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(settings.cors_origins),
        allow_credentials=True,
        allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
        allow_headers=["Accept", "Authorization", "Content-Type"],
    )
    app.add_middleware(SecurityHeadersMiddleware)
    # Accept both the canonical /evaluation routes and the /api/evaluation
    # routes used by direct API clients. Development relies on this middleware
    # because the Vite proxy strips /api; production already relies on it too.
    app.add_middleware(ApiPrefixMiddleware)
    return app


app = create_app()
