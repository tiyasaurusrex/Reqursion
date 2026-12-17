# Replay and security

Register an agent under a project and save its token once. Create an environment linked to that agent. The environment specifies the target base URL, allowed methods, excluded path prefixes, and timeout.

The local agent requires a matching entry in its own configuration. Use the environment ID returned by the API or shown in the dashboard.

```json
{
  "targets": {
    "ENVIRONMENT_UUID": {
      "base_url": "http://127.0.0.1:9002",
      "allowed_methods": ["GET", "POST"],
      "excluded_paths": ["/admin"],
      "timeout_seconds": 10,
      "header_env": {"Authorization": "TEST_AUTHORIZATION"}
    }
  }
}
```

Remove `header_env` when authentication is unnecessary. Otherwise set the named variable locally to the complete header value. Keep credentials out of recordings and source control. The agent omits captured credentials and hop by hop headers, uses the approved base URL with the recorded path and query, and does not follow redirects. The local configuration must approve the same URL and method as the cloud environment.

A user explicitly queues a replay from a recording. Methods that may change data require confirmation and must be enabled in both configurations. A running job whose lease expires is marked failed with an unknown outcome. Check the target before retrying. The response and comparison are stored with the replay run.

The comparison reports status, duration, header changes and JSON path changes. Volatile headers such as Date and Set-Cookie are excluded from the header comparison. Arrays are compared by position. Text values are compared as whole values. Truncated responses are flagged.

## Limitations

A replay can change data or call external services. Use a disposable test environment and restrict allowed routes. Replays do not restore database state, time, or external dependencies. Redacted values cannot be recovered. Replace required credentials locally. Project keys and agent tokens are stored as hashes, and passwords use Argon2. Access tokens are stored in browser session storage. Use HTTPS and a strong JWT secret for any nonlocal installation. The local agent trusts the operator’s approved target configuration and its DNS resolution.

Recordings remain until a user deletes them. Review stored data and delete recordings that are no longer needed. A production retention policy needs an explicit choice of duration and deletion scope.

The API uses process-local rate limits and request size limits. Multiple API instances need a shared rate limiter and trusted proxy configuration.
