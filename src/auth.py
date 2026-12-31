"""Clé partagée et fenêtres glissantes, communes aux alias et aux routes v1."""

import math
import secrets
from collections import deque
from threading import Lock
from time import monotonic

from fastapi import HTTPException, Request, Security
from fastapi.security import APIKeyHeader

header = APIKeyHeader(
    name="X-API-Key", auto_error=False, description="Clé privée locale, sans préfixe."
)


class Limiter:
    def __init__(self, limits, clock=monotonic):
        self.clock = clock
        self.lock = Lock()
        self.limits = limits
        self.events = {k: deque() for k in limits}

    def take(self, group):
        with self.lock:
            now = self.clock()
            q = self.events[group]
            while q and q[0] <= now - 60:
                q.popleft()
            if len(q) >= self.limits[group]:
                wait = max(1, math.ceil(q[0] + 60 - now))
                raise HTTPException(429, headers={"Retry-After": str(wait)})
            q.append(now)


def protect(group):
    async def authorize(request: Request, key: str | None = Security(header)):
        state = request.app.state
        valid = secrets.compare_digest((key or "").encode(), state.settings.key.encode())
        if not valid or len(request.headers.getlist("x-api-key")) != 1:
            state.limiter.take("denied")
            raise HTTPException(401)
        state.limiter.take(group)

    return [Security(authorize)]
