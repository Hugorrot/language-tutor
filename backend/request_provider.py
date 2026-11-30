"""Credentials scoped to one HTTP request, never persisted on the server."""
from contextvars import ContextVar
from dataclasses import dataclass


@dataclass(frozen=True)
class Provider:
    name: str
    key: str


current_provider: ContextVar[Provider | None] = ContextVar("current_provider", default=None)


class ProviderMiddleware:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        headers = dict(scope.get("headers", []))
        name = headers.get(b"x-tutor-provider", b"").decode("ascii", errors="ignore")
        key = headers.get(b"x-tutor-api-key", b"").decode("utf-8", errors="ignore")
        if name or key:
            if name not in ("openai", "openrouter") or not key or len(key) > 512 or "\n" in key or "\r" in key:
                body = b'{"detail":"Choose a provider and a valid API key in Advanced settings."}'
                await send({"type": "http.response.start", "status": 400, "headers": [(b"content-type", b"application/json"), (b"content-length", str(len(body)).encode())]})
                return await send({"type": "http.response.body", "body": body})
        token = current_provider.set(Provider(name, key) if name else None)
        try:
            await self.app(scope, receive, send)
        finally:
            current_provider.reset(token)
