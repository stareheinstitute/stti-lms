"""Gate overrides for required work

Revision ID: e8a3c6d1f5b9
Revises: d7f2b5c9e4a8
Create Date: 2026-12-14 00:00:00.000000
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = 'e8a3c6d1f5b9'
down_revision: Union[str, None] = 'd7f2b5c9e4a8'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    if not sa.inspect(op.get_bind()).has_table('gate_override'):
        op.create_table(
            'gate_override',
            sa.Column('id', sa.Integer(), primary_key=True),
            sa.Column('course_id', sa.BigInteger(), sa.ForeignKey('course.id', ondelete='CASCADE'), nullable=False),
            sa.Column('user_id', sa.Integer(), sa.ForeignKey('user.id', ondelete='CASCADE'), nullable=False),
            sa.Column('activity_id', sa.BigInteger(), sa.ForeignKey('activity.id', ondelete='CASCADE'), nullable=False),
            sa.Column('reason', sa.String(length=500), nullable=False),
            sa.Column('granted_by', sa.Integer(), sa.ForeignKey('user.id', ondelete='SET NULL'), nullable=True),
            sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
            sa.UniqueConstraint('course_id', 'user_id', 'activity_id', name='uq_gate_override_course_user_activity'),
        )
        op.create_index('ix_gate_override_course_id', 'gate_override', ['course_id'])
        op.create_index('ix_gate_override_user_id', 'gate_override', ['user_id'])


def downgrade() -> None:
    op.drop_table('gate_override')
