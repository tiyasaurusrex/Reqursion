from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.security import generate_api_key, hash_api_key
from app.db import get_db
from app.models import Project, User
from app.schemas.project import ProjectCreate, ProjectCreated, ProjectOut

router = APIRouter(prefix="/api/v1/projects", tags=["projects"])


@router.post("", response_model=ProjectCreated, status_code=201)
def create_project(
    payload: ProjectCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> ProjectCreated:
    api_key = generate_api_key()
    project = Project(
        owner_id=user.id,
        name=payload.name.strip(),
        description=payload.description,
        api_key_hash=hash_api_key(api_key),
        api_key_prefix=api_key[:16],
    )
    db.add(project)
    db.commit()
    db.refresh(project)
    return ProjectCreated(**ProjectOut.model_validate(project).model_dump(), api_key=api_key)


@router.get("", response_model=list[ProjectOut])
def list_projects(db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> list[Project]:
    return list(db.scalars(select(Project).where(Project.owner_id == user.id).order_by(Project.created_at.desc())))
