"""Best effort, bounded ASGI recording middleware."""
from __future__ import annotations

import asyncio
import json
import time
from datetime import datetime, timezone
from typing import Any, Callable
from urllib.parse import parse_qsl, urlencode, parse_qs

import httpx

SENSITIVE = {"authorization", "cookie", "set-cookie", "x-api-key", "api-key", "x-auth-token",
             "password", "passwd", "token", "access_token", "refresh_token", "api_key", "secret", "key"}
REDACTED = "[REDACTED]"


def redact(value: Any, fields: set[str]) -> Any:
    if isinstance(value, dict):
        return {k: REDACTED if k.lower() in fields else redact(v, fields) for k, v in value.items()}
    if isinstance(value, list):
        return [redact(v, fields) for v in value]
    return value


def headers(raw, fields):
    return {k.decode("latin-1").lower(): REDACTED if k.decode("latin-1").lower() in fields
            else v.decode("latin-1") for k, v in raw}


def body_value(data, content_type, fields):
    if not data:
        return None
    if "json" in content_type.lower():
        try:
            return redact(json.loads(data), fields)
        except (ValueError, UnicodeDecodeError):
            return None
    # Arbitrary text, form data and binary may contain secrets that field rules cannot identify.
    return None


class ReqursionMiddleware:
    def __init__(self, app: Any, *, api_key: str,
                 endpoint: str = "http://localhost:8000/api/v1/recordings",
                 max_body_bytes: int = 256_000, queue_size: int = 100,
                 excluded_paths: tuple[str, ...] = ("/health",), capture_body: bool = True,
                 timeout_seconds: float = 2, enabled: bool = True,
                 redact_fields: tuple[str, ...] = (),
                 session_id: str | Callable | None = None):
        if max_body_bytes < 0 or queue_size < 1:
            raise ValueError("Body limit must be nonnegative and queue size positive")
        self.app, self.api_key, self.endpoint = app, api_key, endpoint
        self.max_body_bytes, self.capture_body = max_body_bytes, capture_body
        self.excluded_paths, self.enabled = excluded_paths, enabled
        self.timeout = timeout_seconds
        self.fields = SENSITIVE | {f.lower() for f in redact_fields}
        self.session_id = session_id
        self.queue = asyncio.Queue(maxsize=queue_size)
        self.worker = None
        self.loop = None

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or not self.enabled or scope.get("path") in self.excluded_paths:
            return await self.app(scope, receive, send)
        start = time.perf_counter()
        started = datetime.now(timezone.utc)
        request, response = bytearray(), bytearray()
        request_size = response_size = 0
        status, response_headers, streaming = 500, [], False
        async def receive_capture():
            nonlocal request_size
            message = await receive()
            if message["type"] == "http.request" and self.capture_body:
                chunk = message.get("body", b"")
                request_size += len(chunk)
                if request_size <= self.max_body_bytes:
                    request.extend(chunk)
                else:
                    request.clear()
            return message
        async def send_capture(message):
            nonlocal status, response_headers, response_size, streaming
            if message["type"] == "http.response.start":
                status, response_headers = message["status"], message.get("headers", [])
            if message["type"] == "http.response.body":
                streaming = streaming or message.get("more_body", False)
                chunk = message.get("body", b"")
                response_size += len(chunk)
                if self.capture_body and response_size <= self.max_body_bytes:
                    response.extend(chunk)
                else:
                    response.clear()
            await send(message)
        await self.app(scope, receive_capture, send_capture)
        try:
            if streaming:
                return
            rh = headers(scope.get("headers", []), self.fields)
            sh = headers(response_headers, self.fields)
            query = urlencode([(k, REDACTED if k.lower() in self.fields else v)
                for k, v in parse_qsl(scope.get("query_string", b"").decode("latin-1"), keep_blank_values=True)])
            path = scope.get("raw_path", scope["path"].encode()).decode("latin-1")
            url = f"{scope.get('scheme', 'http')}://{rh.get('host', 'localhost')}{path}"
            if query:
                url += "?" + query
            session = self.session_id(scope) if callable(self.session_id) else self.session_id
            self.enqueue({"method": scope["method"], "url": url, "query_params": parse_qs(query, keep_blank_values=True),
                "request_headers": rh, "request_body": body_value(request, rh.get("content-type", ""), self.fields) if request_size <= self.max_body_bytes else None,
                "response_status": status, "response_headers": sh,
                "response_body": body_value(response, sh.get("content-type", ""), self.fields) if response_size <= self.max_body_bytes else None,
                "started_at": started.isoformat(), "duration_ms": round((time.perf_counter()-start)*1000), "session_id": session})
        except Exception:
            # Recording errors must not affect the application's response.
            pass

    def enqueue(self, item):
        loop = asyncio.get_running_loop()
        if self.worker is None or self.loop is not loop or self.worker.done():
            self.loop = loop
            self.worker = loop.create_task(self.send_loop())
        try:
            self.queue.put_nowait(item)
        except asyncio.QueueFull:
            pass

    async def send_loop(self):
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            while True:
                item = await self.queue.get()
                try:
                    await client.post(self.endpoint, json=item, headers={"Authorization": f"Bearer {self.api_key}"})
                except httpx.HTTPError:
                    pass
                finally:
                    self.queue.task_done()
