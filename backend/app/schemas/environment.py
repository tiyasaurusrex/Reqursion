from datetime import datetime
from urllib.parse import urlsplit
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

METHODS = {"GET", "HEAD", "OPTIONS", "POST", "PUT", "PATCH", "DELETE"}

class EnvironmentCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    agent_id: UUID
    base_url: str = Field(max_length=2048)
    timeout_seconds: int = Field(default=10, ge=1, le=60)
    allowed_methods: list[str] = Field(default_factory=lambda: ["GET", "HEAD", "OPTIONS"])
    excluded_paths: list[str] = Field(default_factory=list, max_length=100)
    enabled: bool = True

    @field_validator("base_url")
    @classmethod
    def validate_url(cls, value: str) -> str:
        parts = urlsplit(value)
        if parts.scheme not in {"http", "https"} or not parts.hostname or parts.username or parts.password or parts.query or parts.fragment:
            raise ValueError("Use an HTTP(S) base URL without credentials, query or fragment")
        try:
            parts.port
        except ValueError:
            raise ValueError("Invalid port")
        return value.rstrip("/")

    @field_validator("allowed_methods")
    @classmethod
    def validate_methods(cls, value: list[str]) -> list[str]:
        methods = sorted(set(m.upper() for m in value))
        if not methods or not set(methods) <= METHODS:
            raise ValueError("Choose supported HTTP methods")
        return methods

    @field_validator("excluded_paths")
    @classmethod
    def validate_paths(cls, value: list[str]) -> list[str]:
        if any(not p.startswith("/") for p in value):
            raise ValueError("Excluded paths must start with /")
        return value

class EnvironmentOut(EnvironmentCreate):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    project_id: UUID
    created_at: datetime
