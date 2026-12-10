"""add flashcard db constraints and unique title index

Revision ID: 50755caa8130
Revises: 1fbb7069f070
Create Date: 2026-12-10 08:52:47.597130

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '50755caa8130'
down_revision = '1fbb7069f070'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("flashcards") as batch_op:
        batch_op.create_check_constraint(
            "ck_flashcards_border_radius_range",
            "border_radius >= 0 AND border_radius <= 16",
        )
        batch_op.create_check_constraint(
            "ck_flashcards_color_length",
            "length(front_color) = 7 AND length(back_color) = 7",
        )

    op.execute(
        "CREATE UNIQUE INDEX IF NOT EXISTS uq_flashcards_user_title_lower "
        "ON flashcards (user_id, lower(title))"
    )


def downgrade():
    op.execute("DROP INDEX IF EXISTS uq_flashcards_user_title_lower")

    with op.batch_alter_table("flashcards") as batch_op:
        batch_op.drop_constraint("ck_flashcards_color_length", type_="check")
        batch_op.drop_constraint("ck_flashcards_border_radius_range", type_="check")
