"""add unique folder name index

Revision ID: b7b657febcf5
Revises: 50755caa8130
Create Date: 2026-12-10 09:48:39.680696

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'b7b657febcf5'
down_revision = '50755caa8130'
branch_labels = None
depends_on = None


def upgrade():
    op.execute(
        "CREATE UNIQUE INDEX IF NOT EXISTS uq_folders_user_parent_name_lower "
        "ON folders (user_id, coalesce(parent_id, 0), lower(name))"
    )


def downgrade():
    op.execute("DROP INDEX IF EXISTS uq_folders_user_parent_name_lower")
