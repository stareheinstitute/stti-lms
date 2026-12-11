"""Classes and intakes, rule settings, requests to join

Revision ID: d7c1a55e5b02
Revises: c4t3g0r1e5a6
Create Date: 2026-12-10 00:00:00.000000
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = 'd7c1a55e5b02'
down_revision: Union[str, None] = 'c4t3g0r1e5a6'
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
        inspector, 'intake',
        sa.Column('id', sa.Integer(), primary_key=True),
        _org(),
        sa.Column('name', sa.String(length=120), nullable=False),
        sa.Column('starts_on', sa.Date(), nullable=True),
        sa.Column('archived', sa.Boolean(), nullable=False),
        indexes=('org_id',),
    )
    created_classes = _create(
        inspector, 'teaching_class',
        sa.Column('id', sa.Integer(), primary_key=True),
        _org(),
        sa.Column('class_uuid', sa.String(length=64), nullable=False),
        sa.Column('name', sa.String(length=120), nullable=False),
        _fk('course_id', 'course.id', ondelete='NO ACTION', nullable=True),
        _fk('path_id', 'path.id', ondelete='NO ACTION', nullable=True),
        _fk('intake_id', 'intake.id', ondelete='SET NULL', nullable=True),
        _fk('usergroup_id', 'usergroup.id', unique=True),
        sa.Column('status', sa.String(length=16), nullable=False, server_default='draft'),
        sa.Column('starts_on', sa.Date(), nullable=True),
        sa.Column('ends_on', sa.Date(), nullable=True),
        _when('created_at'),
        sa.CheckConstraint('(course_id IS NULL) <> (path_id IS NULL)', name='ck_teaching_class_one_target'),
        indexes=('org_id', 'course_id', 'path_id'),
    )
    if created_classes:
        op.create_index('ix_teaching_class_class_uuid', 'teaching_class', ['class_uuid'], unique=True)
    for table in ('class_staff', 'class_rep'):
        _create(
            inspector, table,
            _fk('class_id', 'teaching_class.id', primary_key=True),
            _fk('user_id', 'user.id', primary_key=True),
            _org(),
            indexes=('user_id', 'org_id'),
        )
    _create(
        inspector, 'class_enrollment',
        sa.Column('id', sa.Integer(), primary_key=True),
        _org(),
        _fk('class_id', 'teaching_class.id'),
        _fk('user_id', 'user.id'),
        sa.Column('status', sa.String(length=16), nullable=False, server_default='active'),
        sa.Column('source', sa.String(length=16), nullable=False, server_default='staff'),
        _when('joined_at'),
        sa.Column('rules_snapshot', sa.JSON(), nullable=False),
        sa.UniqueConstraint('class_id', 'user_id', name='uq_class_enrollment_class_user'),
        indexes=('org_id', 'class_id', 'user_id'),
    )
    _create(
        inspector, 'rule_settings',
        sa.Column('id', sa.Integer(), primary_key=True),
        _org(),
        sa.Column('scope', sa.String(length=8), nullable=False),
        sa.Column('scope_id', sa.Integer(), nullable=False),
        sa.Column('overrides', sa.JSON(), nullable=False),
        sa.Column('updated_by', sa.Integer(), nullable=True),
        _when('updated_at'),
        sa.UniqueConstraint('scope', 'scope_id', name='uq_rule_settings_scope'),
        indexes=('org_id',),
    )
    _create(
        inspector, 'rules_application',
        sa.Column('id', sa.Integer(), primary_key=True),
        _org(),
        _fk('class_id', 'teaching_class.id'),
        sa.Column('applied_by', sa.Integer(), nullable=False),
        _when('applied_at'),
        sa.Column('students', sa.Integer(), nullable=False),
        indexes=('class_id',),
    )
    created_requests = _create(
        inspector, 'org_join_request',
        sa.Column('id', sa.Integer(), primary_key=True),
        _org(),
        _fk('user_id', 'user.id'),
        sa.Column('status', sa.String(length=16), nullable=False, server_default='pending'),
        sa.Column('reason', sa.String(length=500), nullable=False),
        _when('created_at'),
        sa.Column('decided_by', sa.Integer(), nullable=True),
        _when('decided_at', nullable=True),
        _when('admins_notified_at', nullable=True),
        indexes=('org_id', 'user_id'),
    )
    if created_requests:
        op.create_index(
            'uq_org_join_request_pending', 'org_join_request', ['org_id', 'user_id'], unique=True,
            postgresql_where=sa.text("status = 'pending'"),
        )


def downgrade() -> None:
    for table in (
        'org_join_request', 'rules_application', 'rule_settings', 'class_enrollment',
        'class_rep', 'class_staff', 'teaching_class', 'intake',
    ):
        op.drop_table(table)
