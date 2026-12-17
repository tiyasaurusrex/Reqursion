# Integrations

## Python

Install the local package with `pip install -e sdk-python` from the repository root. Create a project and use its one-time API key.

```python
import os
from fastapi import FastAPI
from reqursion import ReqursionMiddleware

app = FastAPI()
app.add_middleware(
    ReqursionMiddleware,
    api_key=os.environ["REQURSION_API_KEY"],
    endpoint="http://localhost:8000/api/v1/recordings",
    excluded_paths=("/health", "/login"),
    redact_fields=("customer_id",),
    max_body_bytes=256000,
    queue_size=100,
    session_id=lambda scope: dict(scope.get("headers", [])).get(b"x-session-id", b"").decode() or None,
)
```

Set `capture_body=False` to omit bodies or `enabled=False` to disable capture. JSON bodies are redacted recursively. Other body formats are omitted. Streaming responses are passed through without recording.

## Express

Install with `npm install ./sdk-node` from the repository root. The package uses ES modules. Register middleware after the JSON parser so it can read `req.body`.

```js
import express from "express";
import { reqursion } from "reqursion";
const app = express();
app.use(express.json({ limit: "256kb" }));
app.use(reqursion({
  apiKey: process.env.REQURSION_API_KEY,
  endpoint: "http://localhost:8000/api/v1/recordings",
  redactFields: ["customer_id"],
  sessionId: req => req.get("x-session-id") || null
}));
```

Run the example with `cd examples/express-demo`, `npm install`, and `REQURSION_API_KEY=your-key npm start`. It listens on port 9001.

## Recording controls

Use route exclusions, body limits, and field redaction before traffic leaves your application. Review your own payloads for personal data and add fields as needed. The API also redacts common credential fields on ingestion. The SDK queues submissions in memory and drops them when full or unavailable. It does not guarantee delivery.
