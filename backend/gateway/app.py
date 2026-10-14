import logging
import os

from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.staticfiles import StaticFiles

from backend.gateway import settings
from backend.gateway.auth import AuthError, FirebaseVerifier, FirestoreAllowlist, User
from backend.gateway.proxy import ServiceToken, Upstream, UpstreamUnavailable

logger = logging.getLogger(__name__)

MAX_BODY_BYTES = 1_000_000
OPEN_PATHS = ("health",)
OPEN_PREFIXES = ("risk/",)


def create_app(verify, allowlist, upstream, static_dir: str | None = None) -> FastAPI:
    # no public docs page: the gateway should not describe the private API to strangers
    app = FastAPI(title="RiskLens gateway", docs_url=None, redoc_url=None, openapi_url=None)

    def current_user(request: Request) -> User:
        scheme, _, token = request.headers.get("authorization", "").partition(" ")
        if scheme.lower() != "bearer" or not token:
            raise HTTPException(401, "Please sign in.")

        try:
            user = verify(token)
        except AuthError as e:
            raise HTTPException(e.status, e.message)

        if not allowlist.allows(user.email):
            raise HTTPException(403, "This account is not on the access list.")

        return user

    @app.get("/status")
    def status():
        return {"status": "ok"}

    @app.get("/api/me")
    def me(user: User = Depends(current_user)):
        return {"email": user.email}

    @app.api_route("/api/{path:path}", methods=["GET", "POST"])
    async def forward(path: str, request: Request, user: User = Depends(current_user)):
        if path not in OPEN_PATHS and not path.startswith(OPEN_PREFIXES):
            raise HTTPException(404, "Not found.")

        body = await request.body()
        if len(body) > MAX_BODY_BYTES:
            raise HTTPException(413, "The request is too large.")

        try:
            response = await upstream.forward(
                request.method, path, request.url.query, body, request.headers.get("content-type")
            )
        except UpstreamUnavailable as e:
            logger.error("upstream unavailable: %s", e)
            raise HTTPException(502, "The analysis service is not reachable. Please try again.")

        return Response(
            content=response.content,
            status_code=response.status_code,
            media_type=response.headers.get("content-type"),
        )

    if static_dir and os.path.isdir(static_dir):
        app.mount("/", StaticFiles(directory=static_dir, html=True), name="web")

    return app


def build_default_app() -> FastAPI:
    return create_app(
        FirebaseVerifier(settings.FIREBASE_PROJECT_ID),
        FirestoreAllowlist(settings.ALLOWED_USERS_COLLECTION),
        Upstream(settings.API_URL, ServiceToken(settings.API_URL)),
        settings.STATIC_DIR,
    )


app = build_default_app()
