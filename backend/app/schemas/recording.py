from datetime import datetime
from typing import Any
from uuid import UUID

from urllib.parse import urlsplit
from pydantic import BaseModel, ConfigDict, Field, field_validator


class RecordingIn(BaseModel):
    method: str = Field(min_length=1, max_length=16)
    url: str = Field(min_length=1, max_length=4096)
    query_params: dict[str, list[str]] = Field(default_factory=dict)
    request_headers: dict[str, str] = Field(default_factory=dict)
    request_body: Any = None
    response_status: int = Field(ge=100, le=599)
    response_headers: dict[str, str] = Field(default_factory=dict)
    response_body: Any = None
    started_at: datetime
    duration_ms: int = Field(ge=0)
    session_id: str | None = Field(default=None, max_length=128)

    @field_validator("url")
    @classmethod
    def validate_url(cls, value):
        parts = urlsplit(value)
        if parts.scheme not in {"http", "https"} or not parts.hostname or parts.username or parts.password:
            raise ValueError("Expected an HTTP(S) URL without credentials")
        try:
            parts.port
        except ValueError:
            raise ValueError("Invalid URL port")
        return value

    @field_validator("method")
    @classmethod
    def validate_method(cls, value):
        value = value.upper()
        if value not in {"GET", "HEAD", "OPTIONS", "POST", "PUT", "PATCH", "DELETE"}:
            raise ValueError("Unsupported HTTP method")
        return value


class RecordingOut(RecordingIn):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    project_id: UUID
    received_at: datetime


class RecordingPageOut(BaseModel):
    items: list[RecordingOut]
    page: int
    page_size: int
    total: int
    pages: int
