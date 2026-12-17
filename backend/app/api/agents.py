from datetime import datetime, timedelta, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, Header, HTTPException
from sqlalchemy import and_, or_, select, update
from sqlalchemy.orm import Session
from urllib.parse import urlsplit

from app.api.deps import get_current_user
from app.api.recordings import owned_project
from app.core.config import settings
from app.core.security import generate_agent_token, hash_agent_token
from app.db import get_db
from app.models import Agent, Environment, Recording, ReplayJob, User
from app.schemas.agent import (AgentCreate, AgentJobStatusUpdate, AgentOut, AgentPollResponse,
    AgentRegistered, ClaimedReplayJob, ReplayJobCreate, ReplayJobOut, ReplayResultIn)
from app.schemas.recording import RecordingOut
from app.services.comparison import compare_responses
from app.services.redaction import redact

user_router = APIRouter(tags=["agents and replay jobs"])
agent_router = APIRouter(prefix="/api/v1/agent", tags=["agent"])


def authenticated_agent(authorization: str | None, db: Session) -> Agent:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(401, "Agent token required")
    token = authorization.removeprefix("Bearer ").strip()
    agent = db.scalar(select(Agent).where(Agent.token_hash == hash_agent_token(token), Agent.is_active.is_(True)))
    if agent is None:
        raise HTTPException(401, "Invalid or inactive agent token")
    return agent


@user_router.post("/api/v1/projects/{project_id}/agents", response_model=AgentRegistered, status_code=201)
def register_agent(project_id: UUID, payload: AgentCreate, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    owned_project(project_id, user, db)
    token = generate_agent_token()
    agent = Agent(project_id=project_id, name=payload.name, token_hash=hash_agent_token(token), token_prefix=token[:20])
    db.add(agent)
    db.commit()
    db.refresh(agent)
    return AgentRegistered(**AgentOut.model_validate(agent).model_dump(), token=token)


@user_router.get("/api/v1/projects/{project_id}/agents", response_model=list[AgentOut])
def list_agents(project_id: UUID, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    owned_project(project_id, user, db)
    return list(db.scalars(select(Agent).where(Agent.project_id == project_id).order_by(Agent.created_at.desc())))


@user_router.delete("/api/v1/projects/{project_id}/agents/{agent_id}", status_code=204)
def revoke_agent(project_id: UUID, agent_id: UUID, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    owned_project(project_id, user, db)
    agent = db.scalar(select(Agent).where(Agent.id == agent_id, Agent.project_id == project_id))
    if not agent:
        raise HTTPException(404, "Agent not found")
    agent.is_active = False
    db.commit()


@user_router.post("/api/v1/projects/{project_id}/replay-jobs", response_model=ReplayJobOut, status_code=201)
def create_replay_job(project_id: UUID, payload: ReplayJobCreate, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    owned_project(project_id, user, db)
    recording = db.scalar(select(Recording).where(Recording.id == payload.recording_id, Recording.project_id == project_id))
    if not recording:
        raise HTTPException(404, "Recording not found")
    env = db.scalar(select(Environment).where(Environment.id == payload.environment_id, Environment.project_id == project_id, Environment.enabled.is_(True)))
    if not env:
        raise HTTPException(404, "Enabled environment not found")
    method = recording.method.upper()
    if method not in env.allowed_methods:
        raise HTTPException(400, "Method is disabled for this environment")
    if any(urlsplit(recording.url).path.startswith(path) for path in env.excluded_paths):
        raise HTTPException(400, "Route is disabled for this environment")
    if method not in {"GET", "HEAD", "OPTIONS"} and not payload.confirm_unsafe:
        raise HTTPException(400, "Explicit confirmation is required for this method")
    job = ReplayJob(project_id=project_id, recording_id=recording.id, environment_id=env.id, confirmed_unsafe=payload.confirm_unsafe)
    db.add(job)
    db.commit()
    db.refresh(job)
    return job


@user_router.get("/api/v1/projects/{project_id}/replay-jobs", response_model=list[ReplayJobOut])
def list_replay_jobs(project_id: UUID, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    owned_project(project_id, user, db)
    return list(db.scalars(select(ReplayJob).where(ReplayJob.project_id == project_id).order_by(ReplayJob.created_at.desc()).limit(100)))


@user_router.get("/api/v1/projects/{project_id}/replay-jobs/{job_id}", response_model=ReplayJobOut)
def get_replay_job(project_id: UUID, job_id: UUID, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    owned_project(project_id, user, db)
    job = db.scalar(select(ReplayJob).where(ReplayJob.id == job_id, ReplayJob.project_id == project_id))
    if not job:
        raise HTTPException(404, "Replay job not found")
    return job


@agent_router.post("/heartbeat")
def heartbeat(authorization: str | None = Header(default=None), db: Session = Depends(get_db)):
    agent = authenticated_agent(authorization, db)
    agent.last_seen_at = datetime.now(timezone.utc)
    db.commit()
    return {"status": "ok", "agent_id": str(agent.id)}


@agent_router.get("/jobs/next", response_model=AgentPollResponse)
def poll_next_job(authorization: str | None = Header(default=None), db: Session = Depends(get_db)):
    agent = authenticated_agent(authorization, db)
    now = datetime.now(timezone.utc)
    agent.last_seen_at = now
    # A running job may already have caused side effects. Never retry it automatically.
    db.execute(update(ReplayJob).where(ReplayJob.project_id == agent.project_id,
        ReplayJob.status == "running", ReplayJob.lease_expires_at <= now).values(
        status="failed", error="Agent lease expired; execution outcome is unknown", finished_at=now, lease_expires_at=None))
    db.execute(update(ReplayJob).where(ReplayJob.project_id == agent.project_id,
        ReplayJob.status == "assigned", ReplayJob.lease_expires_at <= now,
        ReplayJob.attempt_count >= settings.agent_job_max_attempts).values(
        status="failed", error="Agent lease expired", finished_at=now, lease_expires_at=None))
    available = or_(ReplayJob.status == "pending", and_(ReplayJob.status == "assigned",
        ReplayJob.lease_expires_at <= now, ReplayJob.attempt_count < settings.agent_job_max_attempts))
    job = db.scalar(select(ReplayJob).join(Environment, ReplayJob.environment_id == Environment.id)
        .where(ReplayJob.project_id == agent.project_id, Environment.agent_id == agent.id,
            Environment.enabled.is_(True), available).order_by(ReplayJob.created_at.asc(), ReplayJob.id.asc())
        .with_for_update(skip_locked=True, of=ReplayJob).limit(1))
    if not job:
        db.commit()
        return AgentPollResponse(job=None)
    job.status = "assigned"
    job.agent_id = agent.id
    job.attempt_count += 1
    job.lease_expires_at = now + timedelta(seconds=settings.agent_job_lease_seconds)
    env = db.get(Environment, job.environment_id)
    recording = db.get(Recording, job.recording_id)
    response = AgentPollResponse(job=ClaimedReplayJob(id=job.id, recording_id=job.recording_id,
        status=job.status, lease_expires_at=job.lease_expires_at, attempt_count=job.attempt_count,
        environment={"id": str(env.id), "name": env.name, "base_url": env.base_url,
            "timeout_seconds": env.timeout_seconds, "allowed_methods": env.allowed_methods,
            "excluded_paths": env.excluded_paths}, confirmed_unsafe=job.confirmed_unsafe,
        recording=RecordingOut.model_validate(recording)))
    db.commit()
    return response


def active_job(job_id, agent, attempt, db):
    job = db.scalar(select(ReplayJob).where(ReplayJob.id == job_id, ReplayJob.project_id == agent.project_id)
        .with_for_update())
    if not job or job.agent_id != agent.id:
        raise HTTPException(404, "Replay job not found")
    if job.status not in {"assigned", "running"} or job.attempt_count != attempt or not job.lease_expires_at or job.lease_expires_at <= datetime.now(timezone.utc):
        raise HTTPException(409, "Replay lease is no longer active")
    return job


@agent_router.post("/jobs/{job_id}/status", response_model=ReplayJobOut)
def update_job_status(job_id: UUID, payload: AgentJobStatusUpdate, authorization: str | None = Header(default=None), db: Session = Depends(get_db)):
    agent = authenticated_agent(authorization, db)
    job = active_job(job_id, agent, payload.attempt_count, db)
    now = datetime.now(timezone.utc)
    if payload.status == "running":
        if job.status != "assigned":
            raise HTTPException(409, "Job already started")
        job.status = "running"
        job.started_at = now
        job.lease_expires_at = now + timedelta(seconds=settings.agent_job_lease_seconds)
    else:
        job.status = "failed"
        job.error = payload.error or "Agent reported failure"
        job.finished_at = now
        job.lease_expires_at = None
    agent.last_seen_at = now
    db.commit()
    db.refresh(job)
    return job


@agent_router.post("/jobs/{job_id}/result", response_model=ReplayJobOut)
def submit_result(job_id: UUID, payload: ReplayResultIn, authorization: str | None = Header(default=None), db: Session = Depends(get_db)):
    agent = authenticated_agent(authorization, db)
    job = active_job(job_id, agent, payload.attempt_count, db)
    if job.status != "running":
        raise HTTPException(409, "Replay job is not running")
    if len(payload.model_dump_json().encode()) > settings.max_recording_bytes:
        raise HTTPException(413, "Replay result exceeds size limit")
    recording = db.get(Recording, job.recording_id)
    result = redact(payload.model_dump(exclude={"attempt_count"}))
    job.result = {**result, "comparison": compare_responses(recording, result)}
    job.status = "succeeded"
    job.finished_at = datetime.now(timezone.utc)
    job.lease_expires_at = None
    db.commit()
    db.refresh(job)
    return job
