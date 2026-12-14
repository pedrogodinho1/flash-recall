"""add unique username index

Revision ID: c3a91e4f2b81
Revises: b7b657febcf5
Create Date: 2026-12-14 08:55:00.000000

"""
from alembic import op


# revision identifiers, used by Alembic.
revision = 'c3a91e4f2b81'
down_revision = 'b7b657febcf5'
branch_labels = None
depends_on = None


def upgrade():
    op.execute(
        "CREATE UNIQUE INDEX IF NOT EXISTS uq_users_name_lower "
        "ON users (lower(name))"
    )


def downgrade():
    op.execute("DROP INDEX IF EXISTS uq_users_name_lower")
