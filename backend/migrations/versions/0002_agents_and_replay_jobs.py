"""Add project agents and replay job queue."""

from alembic import op
import sqlalchemy as sa

revision = "0002_agents_and_replay_jobs"
down_revision = "0001_initial"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "agents",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("project_id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("token_hash", sa.String(length=64), nullable=False),
        sa.Column("token_prefix", sa.String(length=24), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_agents_project_id", "agents", ["project_id"])
    op.create_index("ix_agents_token_hash", "agents", ["token_hash"], unique=True)
    op.create_table(
        "replay_jobs",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("project_id", sa.Uuid(), nullable=False),
        sa.Column("recording_id", sa.Uuid(), nullable=False),
        sa.Column("agent_id", sa.Uuid(), nullable=True),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("attempt_count", sa.Integer(), nullable=False),
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column("lease_expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint(
            "status IN ('pending', 'assigned', 'running', 'succeeded', 'failed')",
            name="ck_replay_jobs_status",
        ),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["recording_id"], ["recordings.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["agent_id"], ["agents.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_replay_jobs_project_id", "replay_jobs", ["project_id"])
    op.create_index("ix_replay_jobs_recording_id", "replay_jobs", ["recording_id"])
    op.create_index("ix_replay_jobs_agent_id", "replay_jobs", ["agent_id"])
    op.create_index("ix_replay_jobs_status", "replay_jobs", ["status"])


def downgrade() -> None:
    op.drop_index("ix_replay_jobs_status", table_name="replay_jobs")
    op.drop_index("ix_replay_jobs_agent_id", table_name="replay_jobs")
    op.drop_index("ix_replay_jobs_recording_id", table_name="replay_jobs")
    op.drop_index("ix_replay_jobs_project_id", table_name="replay_jobs")
    op.drop_table("replay_jobs")
    op.drop_index("ix_agents_token_hash", table_name="agents")
    op.drop_index("ix_agents_project_id", table_name="agents")
    op.drop_table("agents")
