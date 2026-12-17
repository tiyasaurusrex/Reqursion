from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.api.recordings import owned_project
from app.core.security import generate_api_key, hash_api_key
from app.db import get_db
from app.models import Project, Recording, ReplayJob, Environment, User

router = APIRouter(tags=["explorer"])

@router.delete("/api/v1/projects/{project_id}/recordings/{recording_id}", status_code=204)
def delete_recording(project_id: UUID, recording_id: UUID, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    owned_project(project_id, user, db)
    record = db.scalar(select(Recording).where(Recording.id == recording_id, Recording.project_id == project_id))
    if not record:
        raise HTTPException(404, "Recording not found")
    db.delete(record)
    db.commit()

@router.get("/api/v1/projects/{project_id}/sessions")
def list_sessions(project_id: UUID, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    owned_project(project_id, user, db)
    rows = db.execute(select(Recording.session_id, func.count(Recording.id).label("count"),
        func.max(Recording.started_at).label("last_activity")).where(Recording.project_id == project_id,
        Recording.session_id.is_not(None)).group_by(Recording.session_id).order_by(func.max(Recording.started_at).desc()))
    return [{"session_id": r.session_id, "count": r.count, "last_activity": r.last_activity} for r in rows]

@router.post("/api/v1/projects/{project_id}/keys/rotate")
def rotate_key(project_id: UUID, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    project = owned_project(project_id, user, db)
    key = generate_api_key()
    project.api_key_hash = hash_api_key(key)
    project.api_key_prefix = key[:16]
    db.commit()
    return {"api_key": key, "api_key_prefix": project.api_key_prefix}

@router.get("/api/v1/projects/{project_id}/overview")
def overview(project_id: UUID, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    owned_project(project_id, user, db)
    def count(model):
        return db.scalar(select(func.count()).select_from(model).where(model.project_id == project_id)) or 0
    return {"recordings": count(Recording), "replays": count(ReplayJob), "environments": count(Environment),
            "recent": [{"id": r.id, "method": r.method, "url": r.url, "response_status": r.response_status,
                         "duration_ms": r.duration_ms, "started_at": r.started_at}
                for r in db.scalars(select(Recording).where(Recording.project_id == project_id)
                    .order_by(Recording.received_at.desc()).limit(8))]}
