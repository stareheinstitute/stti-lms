"""Support tickets

Revision ID: b3f8a1d6c2e5
Revises: a7d2e9c4b1f6
Create Date: 2027-01-02 01:00:00.000000
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = 'b3f8a1d6c2e5'
down_revision: Union[str, None] = 'a7d2e9c4b1f6'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    if not inspector.has_table('support_ticket'):
        op.create_table(
            'support_ticket',
            sa.Column('id', sa.Integer(), primary_key=True),
            sa.Column('ticket_uuid', sa.String(length=64), nullable=False),
            sa.Column('org_id', sa.BigInteger(), sa.ForeignKey('organization.id', ondelete='CASCADE'), nullable=False),
            sa.Column('user_id', sa.Integer(), sa.ForeignKey('user.id', ondelete='CASCADE'), nullable=False),
            sa.Column('subject', sa.String(length=200), nullable=False),
            sa.Column('status', sa.String(length=10), nullable=False),
            sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
            sa.Column('last_message_at', sa.DateTime(timezone=True), nullable=False),
            sa.Column('closed_at', sa.DateTime(timezone=True), nullable=True),
            sa.Column('admin_notified_at', sa.DateTime(timezone=True), nullable=True),
        )
        op.create_index('ix_support_ticket_ticket_uuid', 'support_ticket', ['ticket_uuid'], unique=True)
        op.create_index('ix_support_ticket_org_status', 'support_ticket', ['org_id', 'status'])
        op.create_index('ix_support_ticket_user_created', 'support_ticket', ['user_id', 'created_at'])
    if not inspector.has_table('support_message'):
        op.create_table(
            'support_message',
            sa.Column('id', sa.Integer(), primary_key=True),
            sa.Column('ticket_id', sa.Integer(), sa.ForeignKey('support_ticket.id', ondelete='CASCADE'), nullable=False),
            sa.Column('author_id', sa.Integer(), sa.ForeignKey('user.id', ondelete='SET NULL'), nullable=True),
            sa.Column('from_staff', sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column('body', sa.Text(), nullable=False),
            sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index('ix_support_message_ticket_id', 'support_message', ['ticket_id'])
    if not inspector.has_table('support_email_log'):
        op.create_table(
            'support_email_log',
            sa.Column('id', sa.Integer(), primary_key=True),
            sa.Column('org_id', sa.BigInteger(), sa.ForeignKey('organization.id', ondelete='CASCADE'), nullable=False),
            sa.Column('sent_at', sa.DateTime(timezone=True), nullable=False),
            sa.Column('recipients', sa.Integer(), nullable=False),
        )
        op.create_index('ix_support_email_log_sent_at', 'support_email_log', ['sent_at'])


def downgrade() -> None:
    op.drop_table('support_email_log')
    op.drop_table('support_message')
    op.drop_table('support_ticket')
