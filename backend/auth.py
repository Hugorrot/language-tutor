"""Verify Supabase access tokens and keep the verified user scoped to one request."""

from contextvars import ContextVar
import json

import httpx

import config

current_user_id: ContextVar[str | None] = ContextVar("current_user_id", default=None)


async def _reject(send, status: int, detail: str) -> None:
    body = json.dumps({"detail": detail}).encode()
    await send({"type": "http.response.start", "status": status,
                "headers": [(b"content-type", b"application/json"), (b"content-length", str(len(body)).encode())]})
    await send({"type": "http.response.body", "body": body})


class AuthMiddleware:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if (scope["type"] != "http" or not config.AUTH_ENABLED or
                not scope.get("path", "").startswith("/api/") or
                scope["path"] in ("/api/auth/config", "/api/settings/environment") or
                scope.get("method") == "OPTIONS"):
            return await self.app(scope, receive, send)

        headers = dict(scope.get("headers", []))
        auth = headers.get(b"authorization", b"").decode("ascii", errors="ignore")
        if not auth.startswith("Bearer ") or len(auth) > 8192:
            return await _reject(send, 401, "Sign in to continue.")
        token = auth[7:]
        if not token:
            return await _reject(send, 401, "Sign in to continue.")
        try:
            async with httpx.AsyncClient(timeout=7) as client:
                response = await client.get(
                    config.SUPABASE_URL + "/auth/v1/user",
                    headers={"apikey": config.SUPABASE_PUBLISHABLE_KEY, "Authorization": auth},
                )
        except httpx.RequestError:
            return await _reject(send, 503, "Sign-in service is temporarily unavailable.")
        try:
            user_id = response.json().get("id") if response.status_code == 200 else None
        except ValueError:
            user_id = None
        if not user_id:
            return await _reject(send, 401, "Your sign-in has expired. Sign in again.")
        user_token = current_user_id.set(str(user_id))
        try:
            return await self.app(scope, receive, send)
        finally:
            current_user_id.reset(user_token)
