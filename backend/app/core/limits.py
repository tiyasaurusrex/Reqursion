"""Process-local request limits for the local API."""
from collections import OrderedDict
from time import monotonic

from fastapi import HTTPException
from starlette.responses import JSONResponse

class RequestLimits:
    def __init__(self, app, max_bytes=1_100_000, requests_per_minute=600, auth_per_minute=15):
        self.app = app
        self.max_bytes = max_bytes
        self.general_limit = requests_per_minute
        self.auth_limit = auth_per_minute
        self.windows = OrderedDict()

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["method"] == "OPTIONS":
            return await self.app(scope, receive, send)
        headers = dict(scope["headers"])
        length = headers.get(b"content-length")
        try:
            if length and int(length) > self.max_bytes:
                return await JSONResponse({"detail": "Request exceeds size limit"}, 413)(scope, receive, send)
        except ValueError:
            return await JSONResponse({"detail": "Invalid content length"}, 400)(scope, receive, send)
        ip = (scope.get("client") or ("unknown",))[0]
        auth = scope["path"] in {"/api/v1/auth/signup", "/api/v1/auth/login"}
        key = (ip, auth)
        now = monotonic()
        start, count = self.windows.pop(key, (now, 0))
        if now - start >= 60:
            start, count = now, 0
        count += 1
        self.windows[key] = (start, count)
        if len(self.windows) > 10000:
            self.windows.popitem(last=False)
        if count > (self.auth_limit if auth else self.general_limit):
            return await JSONResponse({"detail": "Too many requests"}, 429,
                headers={"Retry-After": str(max(1, int(60-(now-start))))})(scope, receive, send)
        size = 0
        async def limited_receive():
            nonlocal size
            message = await receive()
            if message["type"] == "http.request":
                size += len(message.get("body", b""))
                if size > self.max_bytes:
                    raise HTTPException(413, "Request exceeds size limit")
            return message
        await self.app(scope, limited_receive, send)
