from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.api.recordings import owned_project
from app.db import get_db
from app.models import Agent, Environment, User
from app.schemas.environment import EnvironmentCreate, EnvironmentOut

router = APIRouter(prefix="/api/v1/projects/{project_id}/environments", tags=["environments"])

@router.post("", response_model=EnvironmentOut, status_code=201)
def create_environment(project_id: UUID, payload: EnvironmentCreate, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    owned_project(project_id, user, db)
    agent = db.scalar(select(Agent).where(Agent.id == payload.agent_id, Agent.project_id == project_id, Agent.is_active.is_(True)))
    if agent is None:
        raise HTTPException(404, "Active agent not found")
    environment = Environment(project_id=project_id, **payload.model_dump())
    db.add(environment)
    db.commit()
    db.refresh(environment)
    return environment

@router.get("", response_model=list[EnvironmentOut])
def list_environments(project_id: UUID, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    owned_project(project_id, user, db)
    return list(db.scalars(select(Environment).where(Environment.project_id == project_id).order_by(Environment.created_at.desc())))

@router.delete("/{environment_id}", status_code=204)
def delete_environment(project_id: UUID, environment_id: UUID, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    owned_project(project_id, user, db)
    environment = db.scalar(select(Environment).where(Environment.id == environment_id, Environment.project_id == project_id))
    if environment is None:
        raise HTTPException(404, "Environment not found")
    environment.enabled = False
    db.commit()
