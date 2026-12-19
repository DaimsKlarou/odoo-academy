"""notes liées à une leçon et à une diapo

Revision ID: 0012
Revises: 0011
Create Date: 2026-12-19 14:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0012"
down_revision: str | None = "0011"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Colonnes facultatives : les notes existantes restent des notes libres (NULL).
    with op.batch_alter_table("notes", schema=None) as batch_op:
        batch_op.add_column(sa.Column("lesson_id", sa.String(length=64), nullable=True))
        batch_op.add_column(sa.Column("slide", sa.Integer(), nullable=True))
        batch_op.create_index(batch_op.f("ix_notes_lesson_id"), ["lesson_id"], unique=False)


def downgrade() -> None:
    with op.batch_alter_table("notes", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_notes_lesson_id"))
        batch_op.drop_column("slide")
        batch_op.drop_column("lesson_id")
