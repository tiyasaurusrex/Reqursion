"""Add replay environments and results."""
from alembic import op
import sqlalchemy as sa

revision = "0003_environments_results"
down_revision = "0002_agents_and_replay_jobs"
branch_labels = None
depends_on = None

def upgrade():
    op.create_table(
        "environments",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("project_id", sa.Uuid(), sa.ForeignKey("projects.id", ondelete="CASCADE"), nullable=False),
        sa.Column("agent_id", sa.Uuid(), sa.ForeignKey("agents.id", ondelete="CASCADE"), nullable=False),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("base_url", sa.String(2048), nullable=False),
        sa.Column("timeout_seconds", sa.Integer(), nullable=False),
        sa.Column("allowed_methods", sa.JSON(), nullable=False),
        sa.Column("excluded_paths", sa.JSON(), nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_environments_project_id", "environments", ["project_id"])
    op.create_index("ix_environments_agent_id", "environments", ["agent_id"])
    op.add_column("replay_jobs", sa.Column("environment_id", sa.Uuid(), nullable=True))
    op.create_foreign_key("fk_replay_jobs_environment", "replay_jobs", "environments", ["environment_id"], ["id"], ondelete="SET NULL")
    op.create_index("ix_replay_jobs_environment_id", "replay_jobs", ["environment_id"])
    op.add_column("replay_jobs", sa.Column("result", sa.JSON(), nullable=True))
    op.add_column("replay_jobs", sa.Column("confirmed_unsafe", sa.Boolean(), server_default=sa.false(), nullable=False))

def downgrade():
    op.drop_column("replay_jobs", "confirmed_unsafe")
    op.drop_column("replay_jobs", "result")
    op.drop_index("ix_replay_jobs_environment_id", table_name="replay_jobs")
    op.drop_constraint("fk_replay_jobs_environment", "replay_jobs", type_="foreignkey")
    op.drop_column("replay_jobs", "environment_id")
    op.drop_table("environments")
