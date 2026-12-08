"""Tables for scheduled and queued work

Revision ID: j0b5t1c2k3q4
Revises: r0s1a2l3e4s5
Create Date: 2026-12-08 00:00:00.000000
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = 'j0b5t1c2k3q4'
down_revision: Union[str, None] = 'r0s1a2l3e4s5'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    if not inspector.has_table('job_schedule'):
        op.create_table(
            'job_schedule',
            sa.Column('name', sa.String(), primary_key=True),
            sa.Column('every_seconds', sa.Integer(), nullable=False),
            sa.Column('last_started_at', sa.DateTime(timezone=True), nullable=True),
            sa.Column('locked_until', sa.DateTime(timezone=True), nullable=True),
            sa.Column('last_error', sa.Text(), nullable=True),
        )
    if not inspector.has_table('job'):
        op.create_table(
            'job',
            sa.Column('id', sa.Integer(), primary_key=True),
            sa.Column('kind', sa.String(), nullable=False),
            sa.Column('payload', sa.JSON(), nullable=False),
            sa.Column('run_after', sa.DateTime(timezone=True), nullable=False),
            sa.Column('attempts', sa.Integer(), nullable=False),
            sa.Column('status', sa.String(), nullable=False),
            sa.Column('last_error', sa.Text(), nullable=True),
            sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index('ix_job_status_run_after', 'job', ['status', 'run_after'])


def downgrade() -> None:
    op.drop_table('job')
    op.drop_table('job_schedule')
