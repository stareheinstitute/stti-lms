"""Class timetables, days off, sessions, meeting links and integration credentials

Revision ID: e8d2b3a9c6f1
Revises: d7c1a55e5b02
Create Date: 2026-12-13 00:00:00.000000
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = 'e8d2b3a9c6f1'
down_revision: Union[str, None] = 'd7c1a55e5b02'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _fk(name, target, *, ondelete='CASCADE', nullable=False, type_=sa.Integer, **kwargs):
    return sa.Column(name, type_(), sa.ForeignKey(target, ondelete=ondelete), nullable=nullable, **kwargs)


def _org():
    return _fk('org_id', 'organization.id', type_=sa.BigInteger)


def _when(name, *, nullable=False):
    return sa.Column(name, sa.DateTime(timezone=True), nullable=nullable)


def _create(inspector, table, *items, indexes=()) -> bool:
    """Create the table and its indexes unless it is already there."""
    if inspector.has_table(table):
        return False
    op.create_table(table, *items)
    for column in indexes:
        op.create_index(f'ix_{table}_{column}', table, [column])
    return True


def upgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    _create(
        inspector, 'class_timetable_rule',
        sa.Column('id', sa.Integer(), primary_key=True),
        _org(),
        _fk('class_id', 'teaching_class.id'),
        sa.Column('weekday', sa.Integer(), nullable=False),
        sa.Column('starts_at_local', sa.Time(), nullable=False),
        sa.Column('duration_minutes', sa.Integer(), nullable=False),
        sa.Column('valid_from', sa.Date(), nullable=True),
        sa.Column('valid_until', sa.Date(), nullable=True),
        sa.CheckConstraint('weekday BETWEEN 0 AND 6', name='ck_timetable_rule_weekday'),
        sa.CheckConstraint('duration_minutes BETWEEN 1 AND 1440', name='ck_timetable_rule_duration'),
        indexes=('org_id', 'class_id'),
    )
    _create(
        inspector, 'calendar_exception',
        sa.Column('id', sa.Integer(), primary_key=True),
        _org(),
        sa.Column('scope', sa.String(length=8), nullable=False),
        _fk('intake_id', 'intake.id', nullable=True),
        _fk('class_id', 'teaching_class.id', nullable=True),
        sa.Column('kind', sa.String(length=8), nullable=False, server_default='holiday'),
        sa.Column('name', sa.String(length=120), nullable=False),
        sa.Column('starts_on', sa.Date(), nullable=False),
        sa.Column('ends_on', sa.Date(), nullable=False),
        sa.CheckConstraint(
            "(scope = 'org' AND intake_id IS NULL AND class_id IS NULL) OR "
            "(scope = 'intake' AND intake_id IS NOT NULL AND class_id IS NULL) OR "
            "(scope = 'class' AND class_id IS NOT NULL AND intake_id IS NULL)",
            name='ck_calendar_exception_scope',
        ),
        sa.CheckConstraint('ends_on >= starts_on', name='ck_calendar_exception_dates'),
        indexes=('org_id', 'intake_id', 'class_id'),
    )
    _create(
        inspector, 'class_session',
        sa.Column('id', sa.Integer(), primary_key=True),
        _org(),
        _fk('class_id', 'teaching_class.id'),
        sa.Column('session_uuid', sa.String(length=64), nullable=False),
        _when('starts_at'),
        _when('ends_at'),
        sa.Column('title', sa.String(length=120), nullable=True),
        sa.Column('status', sa.String(length=12), nullable=False, server_default='scheduled'),
        sa.Column('cancel_reason', sa.String(length=12), nullable=True),
        sa.Column('source', sa.String(length=8), nullable=False, server_default='rule'),
        _fk('rule_id', 'class_timetable_rule.id', ondelete='SET NULL', nullable=True),
        sa.Column('edited', sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column('has_attendance', sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column('counts_for_attendance', sa.Boolean(), nullable=False, server_default=sa.true()),
        _when('created_at'),
        sa.Column('provider', sa.String(length=12), nullable=False, server_default='none'),
        sa.Column('join_url', sa.String(length=500), nullable=True),
        sa.UniqueConstraint('class_id', 'starts_at', name='uq_class_session_class_start'),
        indexes=('org_id', 'class_id', 'starts_at'),
    )
    op.execute('CREATE UNIQUE INDEX IF NOT EXISTS ix_class_session_session_uuid ON class_session (session_uuid)')
    _create(
        inspector, 'class_session_private',
        _fk('session_id', 'class_session.id', primary_key=True),
        sa.Column('external_id', sa.String(length=200), nullable=True),
        sa.Column('host_url', sa.String(length=500), nullable=True),
        sa.Column('sync_state', sa.String(length=8), nullable=False, server_default='ready'),
        sa.Column('error', sa.String(length=300), nullable=True),
        _when('updated_at'),
    )
    _create(
        inspector, 'integration_credential',
        sa.Column('id', sa.Integer(), primary_key=True),
        _org(),
        sa.Column('provider', sa.String(length=24), nullable=False),
        sa.Column('encrypted_token', sa.Text(), nullable=False),
        sa.Column('account_email', sa.String(length=320), nullable=True),
        sa.Column('status', sa.String(length=14), nullable=False, server_default='connected'),
        sa.Column('connected_by', sa.BigInteger(), nullable=True),
        _when('updated_at'),
        sa.UniqueConstraint('org_id', 'provider', name='uq_integration_credential_org_provider'),
        indexes=('org_id',),
    )


def downgrade() -> None:
    for table in (
        'integration_credential', 'class_session_private', 'class_session', 'calendar_exception',
        'class_timetable_rule',
    ):
        op.drop_table(table)
