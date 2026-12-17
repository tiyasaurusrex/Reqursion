from math import ceil
from uuid import UUID

from fastapi import APIRouter, Depends, Header, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.config import settings
from app.core.security import hash_api_key
from app.db import get_db
from app.models import Project, Recording
from app.models import User
from app.services.redaction import redact, redact_url
from app.schemas.recording import RecordingIn, RecordingOut, RecordingPageOut

router = APIRouter(prefix="/api/v1/recordings", tags=["recordings"])


def project_from_api_key(authorization: str | None, db: Session) -> Project:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Project API key required")
    key = authorization.removeprefix("Bearer ").strip()
    project = db.scalar(select(Project).where(Project.api_key_hash == hash_api_key(key)))
    if project is None:
        raise HTTPException(status_code=401, detail="Invalid project API key")
    return project


def owned_project(project_id: UUID, user: User, db: Session) -> Project:
    project = db.scalar(
        select(Project).where(Project.id == project_id, Project.owner_id == user.id)
    )
    if project is None:
        # Return the same result for missing and foreign projects to avoid leaking IDs.
        raise HTTPException(status_code=404, detail="Project not found")
    return project


@router.post("", response_model=RecordingOut, status_code=201)
def ingest_recording(
    payload: RecordingIn,
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> Recording:
    project = project_from_api_key(authorization, db)
    if len(payload.model_dump_json().encode("utf-8")) > settings.max_recording_bytes:
        raise HTTPException(status_code=413, detail="Recording exceeds configured size limit")
    data = redact(payload.model_dump())
    data["url"] = redact_url(data["url"])
    data["method"] = data["method"].upper()
    recording = Recording(project_id=project.id, **data)
    db.add(recording)
    db.commit()
    db.refresh(recording)
    return recording


@router.get("", response_model=list[RecordingOut])
def list_recordings(
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> list[Recording]:
    project = project_from_api_key(authorization, db)
    return list(db.scalars(select(Recording).where(Recording.project_id == project.id).order_by(Recording.received_at.desc()).limit(100)))


projects_router = APIRouter(prefix="/api/v1/projects/{project_id}/recordings", tags=["recordings"])


@projects_router.get("", response_model=RecordingPageOut)
def list_project_recordings(
    project_id: UUID,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    method: str | None = Query(default=None, min_length=1, max_length=16),
    status: int | None = Query(default=None, ge=100, le=599),
    endpoint: str | None = Query(default=None, max_length=512),
    session: str | None = Query(default=None, max_length=128),
    since: str | None = None,
    until: str | None = None,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> RecordingPageOut:
    project = owned_project(project_id, user, db)
    filters = [Recording.project_id == project.id]
    if method:
        filters.append(Recording.method == method.upper())
    if status is not None:
        filters.append(Recording.response_status == status)

    if endpoint:
        filters.append(Recording.url.contains(endpoint, autoescape=True))
    if session:
        filters.append(Recording.session_id == session)
    from datetime import datetime
    for value, lower in ((since, True), (until, False)):
        if value:
            try:
                parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
            except ValueError:
                raise HTTPException(422, "Use an ISO 8601 timestamp")
            filters.append(Recording.started_at >= parsed if lower else Recording.started_at <= parsed)
    total = db.scalar(select(func.count()).select_from(Recording).where(*filters)) or 0
    items = db.scalars(
        select(Recording)
        .where(*filters)
        .order_by(Recording.received_at.desc(), Recording.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    return RecordingPageOut(
        items=list(items),
        page=page,
        page_size=page_size,
        total=total,
        pages=ceil(total / page_size),
    )


@projects_router.get("/{recording_id}", response_model=RecordingOut)
def get_project_recording(
    project_id: UUID,
    recording_id: UUID,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> Recording:
    project = owned_project(project_id, user, db)
    recording = db.scalar(
        select(Recording).where(
            Recording.id == recording_id,
            Recording.project_id == project.id,
        )
    )
    if recording is None:
        raise HTTPException(status_code=404, detail="Recording not found")
    return recording
