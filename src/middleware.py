"""Contrôles ASGI avant décodage par FastAPI, y compris en transfert fragmenté."""

import json
import re
from time import perf_counter
from uuid import uuid4

from starlette.datastructures import Headers, MutableHeaders

from src.audit import log_response
from src.config import MAX_BODY
from src.errors import failure


def same_origin(scope, headers):
    host = headers.get("host", "").lower()
    if len(headers.getlist("host")) != 1 or len(headers.getlist("origin")) > 1:
        return False
    if not re.fullmatch(r"(?:127\.0\.0\.1|localhost|\[::1\]|testserver)(?::[0-9]{1,5})?", host):
        return False
    return "origin" not in headers or headers["origin"] == scope["scheme"] + "://" + host


def reject_constant(value):
    raise ValueError("Constante JSON interdite")


def unique_fields(pairs):
    obj = dict(pairs)
    if len(pairs) != len(obj):
        raise ValueError("Champ en double")
    return obj


class HTTPGuard:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        start = perf_counter()
        state = scope.setdefault("state", {})
        state["request_id"] = uuid4().hex
        status = None

        async def guarded_send(message):
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
                h = MutableHeaders(scope=message)
                h["X-Request-ID"] = state["request_id"]
                h["X-Content-Type-Options"] = "nosniff"
                h["X-Frame-Options"] = "DENY"
                h["Referrer-Policy"] = "no-referrer"
                h["Cache-Control"] = "no-store"
                h["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
                doc = scope["path"] in ("/docs", "/redoc")
                script = "'self' 'unsafe-inline'" if doc else "'self'"
                h["Content-Security-Policy"] = (
                    "default-src 'self'; frame-ancestors 'none'; base-uri 'none'; object-src 'none'; "
                    "form-action 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; "
                    "worker-src 'self' blob:; script-src " + script
                )
            await send(message)

        try:
            await self.dispatch(scope, receive, guarded_send)
        except Exception:
            if status is None:
                await failure(scope, 500)(scope, receive, guarded_send)
            else:
                state["error"] = "response_interrupted"
        finally:
            service = getattr(scope["app"].state, "classifier", None)
            log_response(
                scope,
                status or 500,
                perf_counter() - start,
                service.meta.version if service else None,
            )

    async def dispatch(self, scope, receive, send):
        headers = Headers(scope=scope)

        async def reject(status):
            await failure(scope, status)(scope, receive, send)

        if not same_origin(scope, headers):
            return await reject(403)
        length = headers.get("content-length", "0")
        if not length.isascii() or not length.isdecimal() or len(length) > 15:
            return await reject(400)
        if int(length) > MAX_BODY:
            return await reject(413)
        if scope["method"] != "POST":
            if int(length) or "transfer-encoding" in headers:
                return await reject(400)
            return await self.app(scope, receive, send)
        mime = headers.get("content-type", "")
        if (
            len(headers.getlist("content-type")) != 1
            or "content-encoding" in headers
            or not re.fullmatch(r'application/json(?:\s*;\s*charset="?utf-8"?)?', mime, re.I)
        ):
            return await reject(415)

        body = bytearray()
        while True:
            event = await receive()
            if event["type"] == "http.disconnect":
                return
            chunk = event.get("body", b"")
            if len(body) + len(chunk) > MAX_BODY:
                return await reject(413)
            body.extend(chunk)
            if not event.get("more_body"):
                break
        try:
            json.loads(
                body.decode("utf-8"),
                parse_constant=reject_constant,
                object_pairs_hook=unique_fields,
            )
        except (ValueError, RecursionError):
            return await reject(400)

        async def replay():
            nonlocal body
            if body is None:
                return await receive()
            payload, body = bytes(body), None
            return {"type": "http.request", "body": payload, "more_body": False}

        await self.app(scope, replay, send)
