"""Audit log entries

Revision ID: a7d2e9c4b1f6
Revises: f1a7c3e9b2d4
Create Date: 2027-01-02 00:00:00.000000
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = 'a7d2e9c4b1f6'
down_revision: Union[str, None] = 'f1a7c3e9b2d4'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    if sa.inspect(op.get_bind()).has_table('audit_log_entry'):
        return
    op.create_table(
        'audit_log_entry',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('org_id', sa.BigInteger(), sa.ForeignKey('organization.id', ondelete='CASCADE'), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('actor_id', sa.Integer(), nullable=True),
        sa.Column('actor_label', sa.String(length=200), nullable=False),
        sa.Column('action', sa.String(length=80), nullable=False),
        sa.Column('target_type', sa.String(length=40), nullable=True),
        sa.Column('target_id', sa.String(length=120), nullable=True),
        sa.Column('target_name', sa.String(length=200), nullable=True),
        sa.Column('outcome', sa.String(length=10), nullable=False),
        sa.Column('reason', sa.String(length=300), nullable=True),
        sa.Column('via', sa.String(length=20), nullable=True),
        sa.Column('before', sa.JSON(), nullable=True),
        sa.Column('after', sa.JSON(), nullable=True),
        sa.Column('details', sa.JSON(), nullable=True),
    )
    op.create_index('ix_audit_log_entry_org_created', 'audit_log_entry', ['org_id', 'created_at'])
    op.create_index('ix_audit_log_entry_org_action', 'audit_log_entry', ['org_id', 'action'])


def downgrade() -> None:
    op.drop_table('audit_log_entry')
