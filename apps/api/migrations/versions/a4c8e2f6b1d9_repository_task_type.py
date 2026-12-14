"""Repository submission task type

Revision ID: a4c8e2f6b1d9
Revises: f3a9d1c7b2e5
Create Date: 2026-12-14 00:00:00.000000
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = 'a4c8e2f6b1d9'
down_revision: Union[str, None] = 'f3a9d1c7b2e5'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name != 'postgresql':
        return
    exists = bind.execute(sa.text("SELECT 1 FROM pg_type WHERE typname = 'assignmenttasktypeenum'")).first()
    if exists is None:
        return
    # ALTER TYPE ... ADD VALUE cannot run inside a transaction block.
    op.execute("COMMIT")
    op.execute("ALTER TYPE assignmenttasktypeenum ADD VALUE IF NOT EXISTS 'REPOSITORY'")


def downgrade() -> None:
    # A value cannot be removed from a Postgres enum; unused values are harmless.
    pass
