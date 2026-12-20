"""langue des labs : langue de l'interface Odoo dans les instances de l'apprenant

Tous les comptes existants passent en français (fr_FR) ; chacun peut choisir l'anglais dans ses réglages.

Revision ID: 0015
Revises: 0014
Create Date: 2026-12-20 10:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0015"
down_revision: str | None = "0014"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("users") as batch:
        batch.add_column(sa.Column("lab_lang", sa.String(length=5), server_default="fr_FR", nullable=False))


def downgrade() -> None:
    with op.batch_alter_table("users") as batch:
        batch.drop_column("lab_lang")
