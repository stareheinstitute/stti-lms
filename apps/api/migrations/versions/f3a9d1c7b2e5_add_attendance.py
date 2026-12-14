"""Attendance records and their history

Revision ID: f3a9d1c7b2e5
Revises: e8d2b3a9c6f1
Create Date: 2026-12-14 00:00:00.000000
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = 'f3a9d1c7b2e5'
down_revision: Union[str, None] = 'e8d2b3a9c6f1'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _columns(*, nullable_actor=True):
    return (
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('org_id', sa.BigInteger(), sa.ForeignKey('organization.id', ondelete='CASCADE'), nullable=False),
        sa.Column('session_id', sa.Integer(), sa.ForeignKey('class_session.id', ondelete='CASCADE'), nullable=False),
        sa.Column('user_id', sa.Integer(), sa.ForeignKey('user.id', ondelete='CASCADE'), nullable=False),
        sa.Column('status', sa.String(length=8), nullable=False),
        sa.Column('marked_by', sa.Integer(), sa.ForeignKey('user.id', ondelete='SET NULL'), nullable=True),
        sa.Column('source', sa.String(length=14), nullable=False),
        sa.Column('marked_at', sa.DateTime(timezone=True), nullable=False),
    )


def _create(inspector, table, *items, indexes):
    if inspector.has_table(table):
        return
    op.create_table(table, *items)
    for column in indexes:
        op.create_index(f'ix_{table}_{column}', table, [column])


def upgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    _create(
        inspector, 'attendance_record', *_columns(),
        sa.UniqueConstraint('session_id', 'user_id', name='uq_attendance_session_user'),
        indexes=('org_id', 'session_id', 'user_id', 'marked_by'),
    )
    _create(
        inspector, 'attendance_change', *_columns(),
        indexes=('org_id', 'session_id', 'user_id', 'marked_by'),
    )


def downgrade() -> None:
    op.drop_table('attendance_change')
    op.drop_table('attendance_record')
