import time

import httpx
from google.auth.transport import requests as google_requests
from google.oauth2 import id_token
from starlette.concurrency import run_in_threadpool


class UpstreamUnavailable(Exception):
    pass


class ServiceToken:
    """the identity token this service uses to call the private API. on Cloud Run it comes from the metadata server."""

    def __init__(self, audience: str, fetch=None, ttl: float = 50 * 60, clock=time.monotonic):
        self.audience = audience
        self.fetch = fetch or (lambda audience: id_token.fetch_id_token(google_requests.Request(), audience))
        self.ttl = ttl
        self.clock = clock
        self._token = ""
        self._at = -ttl

    def __call__(self) -> str:
        if self.clock() - self._at >= self.ttl:
            self._token = self.fetch(self.audience)
            self._at = self.clock()
        return self._token


class Upstream:
    def __init__(self, base_url: str, token_provider, client: httpx.AsyncClient | None = None):
        self.base_url = base_url.rstrip("/")
        self.token_provider = token_provider
        self.client = client or httpx.AsyncClient(timeout=300)

    async def forward(self, method: str, path: str, query: str, body: bytes, content_type: str | None) -> httpx.Response:
        token = await run_in_threadpool(self.token_provider)
        headers = {"Authorization": f"Bearer {token}"}
        if content_type:
            headers["Content-Type"] = content_type

        url = f"{self.base_url}/{path}" + (f"?{query}" if query else "")
        try:
            return await self.client.request(method, url, content=body or None, headers=headers)
        except httpx.HTTPError as e:
            raise UpstreamUnavailable(str(e))
