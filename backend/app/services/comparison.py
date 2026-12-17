"""Compare JSON values using paths, preserving the difference between null and missing."""
import json

VOLATILE_HEADERS = {"date", "set-cookie", "x-request-id", "x-correlation-id", "traceparent", "server-timing", "content-length"}

def compare_json(original, replayed, path="$"):
    changes = []
    def visit(a, b, current):
        if isinstance(a, dict) and isinstance(b, dict):
            for key in sorted(a.keys() | b.keys()):
                child = current + ("." + key if key.isidentifier() else "[" + json.dumps(key) + "]")
                if key not in a:
                    changes.append({"path": child, "kind": "added", "after": b[key]})
                elif key not in b:
                    changes.append({"path": child, "kind": "removed", "before": a[key]})
                else:
                    visit(a[key], b[key], child)
        elif isinstance(a, list) and isinstance(b, list):
            for index in range(max(len(a), len(b))):
                child = f"{current}[{index}]"
                if index >= len(a):
                    changes.append({"path": child, "kind": "added", "after": b[index]})
                elif index >= len(b):
                    changes.append({"path": child, "kind": "removed", "before": a[index]})
                else:
                    visit(a[index], b[index], child)
        elif type(a) is not type(b) or a != b:
            changes.append({"path": current, "kind": "changed", "before": a, "after": b})
    visit(original, replayed, path)
    return changes

def compare_responses(recording, result):
    before = {k.lower(): v for k, v in recording.response_headers.items()}
    after = {k.lower(): v for k, v in result.get("headers", {}).items()}
    headers = []
    for key in sorted((before.keys() | after.keys()) - VOLATILE_HEADERS):
        if key not in before:
            headers.append({"name": key, "kind": "added", "after": after[key]})
        elif key not in after:
            headers.append({"name": key, "kind": "removed", "before": before[key]})
        elif before[key] != after[key]:
            headers.append({"name": key, "kind": "changed", "before": before[key], "after": after[key]})
    return {
        "status": {"before": recording.response_status, "after": result["status_code"], "changed": recording.response_status != result["status_code"]},
        "duration_ms": {"before": recording.duration_ms, "after": result["duration_ms"]},
        "headers": headers,
        "body": compare_json(recording.response_body, result.get("body")),
        "truncated": result.get("truncated", False),
    }
