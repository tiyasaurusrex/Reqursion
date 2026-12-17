"""Remove common secrets from data received by the API."""
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

SENSITIVE = {"authorization", "cookie", "set-cookie", "x-api-key", "api-key", "api_key", "x-auth-token", "password", "passwd", "token", "access_token", "refresh_token", "secret", "key"}

def redact(value):
    if isinstance(value, dict):
        return {k: (["[REDACTED]"] * len(v) if isinstance(v, list) else "[REDACTED]") if k.lower() in SENSITIVE else redact(v) for k, v in value.items()}
    if isinstance(value, list):
        return [redact(v) for v in value]
    return value

def redact_url(url):
    parts = urlsplit(url)
    query = urlencode([(k, "[REDACTED]" if k.lower() in SENSITIVE else v) for k, v in parse_qsl(parts.query, keep_blank_values=True)])
    return urlunsplit((parts.scheme, parts.netloc.split("@")[-1], parts.path, query, ""))
