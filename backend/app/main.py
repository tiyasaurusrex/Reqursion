from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import agents, auth, environments, explorer, projects, recordings
from app.core.config import settings
from app.core.limits import RequestLimits

app = FastAPI(title=settings.app_name, version="0.1.0")
app.add_middleware(RequestLimits, max_bytes=settings.max_recording_bytes + 100_000)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)
app.include_router(auth.router)
app.include_router(projects.router)
app.include_router(recordings.router)
app.include_router(recordings.projects_router)
app.include_router(agents.user_router)
app.include_router(agents.agent_router)
app.include_router(environments.router)
app.include_router(explorer.router)


@app.get("/")
def root() -> dict[str, str]:
    return {"service": "Reqursion API", "docs": "/docs", "health": "/health"}


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
