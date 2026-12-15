"""add unique exercise name index

Revision ID: 0dcea574c817
Revises: 65692344f193
Create Date: 2026-12-15 09:24:26.622635

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '0dcea574c817'
down_revision = '65692344f193'
branch_labels = None
depends_on = None


def upgrade():
    op.execute(
        "CREATE UNIQUE INDEX IF NOT EXISTS uq_exercises_user_name_lower "
        "ON exercises (user_id, lower(name))"
    )


def downgrade():
    op.execute("DROP INDEX IF EXISTS uq_exercises_user_name_lower")
