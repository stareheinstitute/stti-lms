"""Daily AI call counter and rubric templates

Revision ID: b5d9f3a7c2e8
Revises: a4c8e2f6b1d9
Create Date: 2026-12-14 00:00:00.000000
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = 'b5d9f3a7c2e8'
down_revision: Union[str, None] = 'a4c8e2f6b1d9'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    if not inspector.has_table('ai_call_counter'):
        op.create_table(
            'ai_call_counter',
            sa.Column('counter_key', sa.String(length=64), primary_key=True),
            sa.Column('calls', sa.Integer(), nullable=False, server_default='0'),
        )
    if not inspector.has_table('rubric_template'):
        op.create_table(
            'rubric_template',
            sa.Column('id', sa.Integer(), primary_key=True),
            sa.Column('org_id', sa.BigInteger(), sa.ForeignKey('organization.id', ondelete='CASCADE'), nullable=False),
            sa.Column('name', sa.String(length=120), nullable=False),
            sa.Column('criteria', sa.JSON(), nullable=False),
            sa.Column('created_by', sa.Integer(), sa.ForeignKey('user.id', ondelete='SET NULL'), nullable=True),
            sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index('ix_rubric_template_org_id', 'rubric_template', ['org_id'])


def downgrade() -> None:
    op.drop_table('rubric_template')
    op.drop_table('ai_call_counter')
