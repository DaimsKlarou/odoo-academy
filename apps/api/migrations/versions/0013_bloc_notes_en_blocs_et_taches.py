"""bloc-notes en blocs : pages, sous-pages, favoris et tâches à échéance

Revision ID: 0013
Revises: 0012
Create Date: 2026-12-19 16:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

import app.models

revision: str = "0013"
down_revision: str | None = "0012"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Colonnes facultatives : les notes existantes restent des notes Markdown, converties à l'ouverture.
    with op.batch_alter_table("notes", schema=None) as batch_op:
        batch_op.add_column(sa.Column("content", sa.JSON(), nullable=True))
        batch_op.add_column(sa.Column("icon", sa.String(length=16), nullable=True))
        batch_op.add_column(sa.Column("parent_id", sa.Uuid(), nullable=True))
        batch_op.add_column(sa.Column("pinned", sa.Boolean(), server_default=sa.false(), nullable=False))
        batch_op.create_index(batch_op.f("ix_notes_parent_id"), ["parent_id"], unique=False)
        batch_op.create_foreign_key("fk_notes_parent_id_notes", "notes", ["parent_id"], ["id"], ondelete="CASCADE")

    op.create_table(
        "note_tasks",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("note_id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("tid", sa.String(length=40), nullable=False),
        sa.Column("text", sa.String(length=500), nullable=False),
        sa.Column("due_at", app.models.UTCDateTime(), nullable=True),
        sa.Column("remind", sa.Boolean(), nullable=False),
        sa.Column("done", sa.Boolean(), nullable=False),
        sa.Column("notified_at", app.models.UTCDateTime(), nullable=True),
        sa.ForeignKeyConstraint(["note_id"], ["notes.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("note_tasks", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_note_tasks_note_id"), ["note_id"], unique=False)
        batch_op.create_index("ix_note_task_user_open", ["user_id", "done", "due_at"], unique=False)


def downgrade() -> None:
    with op.batch_alter_table("note_tasks", schema=None) as batch_op:
        batch_op.drop_index("ix_note_task_user_open")
        batch_op.drop_index(batch_op.f("ix_note_tasks_note_id"))
    op.drop_table("note_tasks")
    with op.batch_alter_table("notes", schema=None) as batch_op:
        batch_op.drop_constraint("fk_notes_parent_id_notes", type_="foreignkey")
        batch_op.drop_index(batch_op.f("ix_notes_parent_id"))
        batch_op.drop_column("pinned")
        batch_op.drop_column("parent_id")
        batch_op.drop_column("icon")
        batch_op.drop_column("content")
