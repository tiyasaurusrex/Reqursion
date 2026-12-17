# Ingestion API

Create an account and project in the dashboard. Save the project API key when it is shown. Send it as a bearer token to `POST /api/v1/recordings`.

```json
{
  "method": "POST",
  "url": "http://localhost:9000/api/orders?source=demo",
  "query_params": {"source": ["demo"]},
  "request_headers": {"content-type": "application/json"},
  "request_body": {"product_id": 42},
  "response_status": 200,
  "response_headers": {"content-type": "application/json"},
  "response_body": {"order_id": 1042},
  "started_at": "2026-12-01T12:00:00Z",
  "duration_ms": 18,
  "session_id": "demo-session"
}
```

The API returns the stored recording with its ID and project ID. It accepts HTTP and HTTPS URLs and common HTTP methods. The default maximum serialized recording size is 1 MB. Project keys only access their own project. Rotate a key in Settings if it is exposed.

Signed-in users can list recordings with `GET /api/v1/projects/{project_id}/recordings`. Query parameters include `page`, `page_size`, `method`, `status`, `endpoint`, `session`, `since`, and `until`. Use the same project path with `/{recording_id}` to fetch or delete a recording. Deleting a recording also removes its replay history.
