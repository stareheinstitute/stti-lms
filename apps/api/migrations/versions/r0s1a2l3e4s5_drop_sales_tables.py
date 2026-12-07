"""Drop the tables of the removed sales and multi-organisation features

Revision ID: r0s1a2l3e4s5
Revises: x4p1a2s3t4m5
Create Date: 2026-12-07 00:00:00.000000

Usage billing, trials, downgrades, plan history, packs, custom domains and the
lifecycle sales emails no longer have models. A table is dropped only when it
holds no rows; otherwise the whole step fails and nothing is dropped, so no
record is lost without someone deciding to lose it. Some of these tables were
only ever created from the models, so any of them may be absent.

There is no way back: the code that read these tables is gone.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = 'r0s1a2l3e4s5'
down_revision: Union[str, None] = 'x4p1a2s3t4m5'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

TABLES = (
    'usageevent',
    'org_trial',
    'org_downgrade',
    'organization_plan_history',
    'orgpack',
    'customdomain',
    'nudge_send',
)


def upgrade() -> None:
    bind = op.get_bind()
    present = [name for name in TABLES if sa.inspect(bind).has_table(name)]
    filled = [
        name for name in present
        if bind.execute(sa.select(sa.literal(1)).select_from(sa.table(name)).limit(1)).first()
    ]
    if filled:
        raise RuntimeError(
            f"These tables still hold rows: {', '.join(filled)}. Export or delete "
            "the rows, then run the migration again."
        )
    for name in present:
        op.drop_table(name)


def downgrade() -> None:
    pass
