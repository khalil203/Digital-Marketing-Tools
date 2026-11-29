"""creator submissions: past brand collaborations

Revision ID: 0004
Revises: 0003
"""
from alembic import op
import sqlalchemy as sa

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("creator_submissions", sa.Column("past_collaborations", sa.JSON(), nullable=True))


def downgrade() -> None:
    op.drop_column("creator_submissions", "past_collaborations")
