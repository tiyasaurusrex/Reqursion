from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.recording import RecordingOut


class AgentCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)

    @field_validator("name")
    @classmethod
    def trim_name(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Agent name cannot be blank")
        return value


class AgentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    project_id: UUID
    name: str
    token_prefix: str
    is_active: bool
    last_seen_at: datetime | None
    created_at: datetime


class AgentRegistered(AgentOut):
    token: str


class ReplayJobCreate(BaseModel):
    recording_id: UUID
    environment_id: UUID
    confirm_unsafe: bool = False


class ReplayJobOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    project_id: UUID
    recording_id: UUID
    agent_id: UUID | None
    environment_id: UUID | None
    status: str
    attempt_count: int
    error: str | None
    result: dict | None
    lease_expires_at: datetime | None
    started_at: datetime | None
    finished_at: datetime | None
    created_at: datetime


class ClaimedReplayJob(BaseModel):
    id: UUID
    recording_id: UUID
    status: str
    lease_expires_at: datetime
    attempt_count: int
    environment: dict
    confirmed_unsafe: bool
    recording: RecordingOut


class AgentPollResponse(BaseModel):
    job: ClaimedReplayJob | None


class AgentJobStatusUpdate(BaseModel):
    status: str = Field(pattern="^(running|failed)$")
    attempt_count: int = Field(ge=1)
    error: str | None = Field(default=None, max_length=2000)


class ReplayResultIn(BaseModel):
    attempt_count: int = Field(ge=1)
    status_code: int = Field(ge=100, le=599)
    headers: dict[str, str] = Field(default_factory=dict)
    body: object = None
    duration_ms: int = Field(ge=0)
    truncated: bool = False
