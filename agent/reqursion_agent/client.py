from __future__ import annotations

import os
from typing import Any

import httpx

class ReqursionAgentClient:
    def __init__(self, base_url: str, token: str, timeout: float = 10.0):
        if not token:
            raise ValueError("An agent token is required")
        self.base_url = base_url.rstrip("/")
        self.headers = {"Authorization": f"Bearer {token}"}
        self.timeout = timeout

    @classmethod
    def from_env(cls):
        token = os.environ.get("REQURSION_AGENT_TOKEN", "")
        if not token:
            raise RuntimeError("Set REQURSION_AGENT_TOKEN before starting the agent")
        return cls(os.environ.get("REQURSION_URL", "http://localhost:8000"), token)

    async def _request(self, method: str, path: str, **kwargs: Any):
        async with httpx.AsyncClient(base_url=self.base_url, headers=self.headers, timeout=self.timeout, trust_env=False) as client:
            response = await client.request(method, path, **kwargs)
            response.raise_for_status()
            return response.json()

    async def heartbeat(self):
        return await self._request("POST", "/api/v1/agent/heartbeat")

    async def poll_next_job(self):
        return (await self._request("GET", "/api/v1/agent/jobs/next"))["job"]

    async def mark_running(self, job_id, attempt):
        return await self._request("POST", f"/api/v1/agent/jobs/{job_id}/status", json={"status": "running", "attempt_count": attempt})

    async def mark_failed(self, job_id, attempt, error):
        return await self._request("POST", f"/api/v1/agent/jobs/{job_id}/status", json={"status": "failed", "attempt_count": attempt, "error": error[:2000]})

    async def submit_result(self, job_id, result):
        return await self._request("POST", f"/api/v1/agent/jobs/{job_id}/result", json=result)
