import json
import time
from urllib.parse import unquote, urlsplit, urlunsplit

import httpx

SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}
DROP_HEADERS = {"host", "content-length", "connection", "transfer-encoding", "keep-alive", "upgrade",
                "proxy-authorization", "proxy-authenticate", "te", "trailer", "authorization", "cookie",
                "x-api-key", "api-key", "x-auth-token", "accept-encoding"}
SECRET_HEADERS = {"authorization", "set-cookie", "cookie", "x-api-key", "api-key", "x-auth-token"}

def normalized_base(value):
    parts = urlsplit(value)
    if parts.scheme not in {"http", "https"} or not parts.hostname or parts.username or parts.password or parts.query or parts.fragment:
        raise ValueError("Invalid approved base URL")
    return str(httpx.URL(value)).rstrip("/")

async def execute(job, approved_targets, max_bytes=256000):
    env = job["environment"]
    local = approved_targets.get(env["id"])
    if not local or normalized_base(local["base_url"]) != normalized_base(env["base_url"]):
        raise ValueError("Environment URL is not approved in the local agent configuration")
    base = normalized_base(local["base_url"])
    recording = job["recording"]
    method = recording["method"].upper()
    if method not in env["allowed_methods"] or method not in local.get("allowed_methods", SAFE_METHODS):
        raise ValueError("Method is not approved")
    if method not in SAFE_METHODS and not job["confirmed_unsafe"]:
        raise ValueError("Unsafe method requires confirmation")
    parts = urlsplit(recording["url"])
    path = parts.path or "/"
    decoded = unquote(path)
    if not path.startswith("/") or decoded.startswith("//") or "\\" in decoded or any(p in {".", ".."} for p in decoded.split("/")):
        raise ValueError("Invalid recorded path")
    if any(decoded.startswith(p) for p in env.get("excluded_paths", []) + local.get("excluded_paths", [])):
        raise ValueError("Route is excluded")
    # Build from the approved base and the recorded path only. The original host is never used.
    target = base + path + ("?" + parts.query if parts.query else "")
    headers = {k: v for k, v in recording["request_headers"].items()
               if k.lower() not in DROP_HEADERS and v != "[REDACTED]"}
    headers.update(local.get("header_overrides", {}))
    import os
    for name, variable in local.get("header_env", {}).items():
        if variable not in os.environ:
            raise ValueError("Required local header environment variable is missing")
        headers[name] = os.environ[variable]
    body = recording.get("request_body")
    kwargs = {}
    if body is not None:
        if isinstance(body, (dict, list, int, float, bool)) or any(k.lower() == "content-type" and "json" in v.lower() for k, v in headers.items()):
            kwargs["json"] = body
        else:
            kwargs["content"] = str(body).encode()
    start = time.perf_counter()
    timeout = min(env["timeout_seconds"], local.get("timeout_seconds", 10))
    async with httpx.AsyncClient(timeout=timeout, follow_redirects=False, trust_env=False) as client:
        async with client.stream(method, target, headers=headers, **kwargs) as response:
            data = bytearray()
            truncated = False
            async for chunk in response.aiter_bytes():
                if len(data) + len(chunk) > max_bytes:
                    data.extend(chunk[:max_bytes-len(data)])
                    truncated = True
                    break
                data.extend(chunk)
            response_headers = {k: ("[REDACTED]" if k.lower() in SECRET_HEADERS else v)
                                for k, v in response.headers.items()}
            content_type = response.headers.get("content-type", "")
            if "json" in content_type and not truncated:
                try:
                    value = json.loads(data)
                except (ValueError, UnicodeDecodeError):
                    value = data.decode("utf-8", errors="replace")
            else:
                value = data.decode("utf-8", errors="replace") if data else None
            return {"attempt_count": job["attempt_count"], "status_code": response.status_code,
                    "headers": response_headers, "body": value, "truncated": truncated,
                    "duration_ms": round((time.perf_counter()-start)*1000)}
