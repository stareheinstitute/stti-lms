"""Graduation: soft-revoked certificates linked to class enrollments, and graduation overrides

Revision ID: f1a7c3e9b2d4
Revises: d1f4b7a9c3e8
Create Date: 2027-01-01 00:00:00.000000
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = 'f1a7c3e9b2d4'
down_revision: Union[str, None] = 'd1f4b7a9c3e8'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

NEW_CERTIFICATE_COLUMNS = (
    ('class_enrollment_id', lambda: sa.Column('class_enrollment_id', sa.Integer(), sa.ForeignKey('class_enrollment.id', ondelete='SET NULL'), nullable=True)),
    ('rules_snapshot', lambda: sa.Column('rules_snapshot', sa.JSON(), nullable=True)),
    ('issued_by_exception', lambda: sa.Column('issued_by_exception', sa.Boolean(), nullable=False, server_default=sa.false())),
    ('revoked_at', lambda: sa.Column('revoked_at', sa.String(length=40), nullable=True)),
    ('revoked_by', lambda: sa.Column('revoked_by', sa.Integer(), sa.ForeignKey('user.id', ondelete='SET NULL'), nullable=True)),
    ('revoke_reason', lambda: sa.Column('revoke_reason', sa.String(length=500), nullable=True)),
    ('review_flag', lambda: sa.Column('review_flag', sa.String(length=500), nullable=True)),
)


def upgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    have = {c['name'] for c in inspector.get_columns('certificateuser')}
    for name, column in NEW_CERTIFICATE_COLUMNS:
        if name not in have:
            op.add_column('certificateuser', column())
    if not inspector.has_table('graduation_override'):
        op.create_table(
            'graduation_override',
            sa.Column('id', sa.Integer(), primary_key=True),
            sa.Column('override_uuid', sa.String(length=64), nullable=False),
            sa.Column('org_id', sa.BigInteger(), sa.ForeignKey('organization.id', ondelete='CASCADE'), nullable=False),
            sa.Column('user_id', sa.Integer(), sa.ForeignKey('user.id', ondelete='CASCADE'), nullable=False),
            sa.Column('course_id', sa.BigInteger(), sa.ForeignKey('course.id', ondelete='CASCADE'), nullable=False),
            sa.Column('class_enrollment_id', sa.Integer(), sa.ForeignKey('class_enrollment.id', ondelete='SET NULL'), nullable=True),
            sa.Column('status', sa.String(length=16), nullable=False, server_default='pending'),
            sa.Column('reason', sa.String(length=1000), nullable=False),
            sa.Column('unmet_when_requested', sa.JSON(), nullable=False),
            sa.Column('unmet_when_decided', sa.JSON(), nullable=True),
            sa.Column('requested_by', sa.Integer(), sa.ForeignKey('user.id', ondelete='SET NULL'), nullable=True),
            sa.Column('requested_at', sa.DateTime(timezone=True), nullable=False),
            sa.Column('decided_by', sa.Integer(), sa.ForeignKey('user.id', ondelete='SET NULL'), nullable=True),
            sa.Column('decided_at', sa.DateTime(timezone=True), nullable=True),
            sa.Column('decision_note', sa.String(length=500), nullable=True),
            sa.Column('self_approved', sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column('certificate_uuid', sa.String(length=64), nullable=True),
        )
        op.create_index('ix_graduation_override_override_uuid', 'graduation_override', ['override_uuid'], unique=True)
        op.create_index('ix_graduation_override_org_id', 'graduation_override', ['org_id'])
        op.create_index('ix_graduation_override_user_id', 'graduation_override', ['user_id'])
        op.create_index('ix_graduation_override_course_id', 'graduation_override', ['course_id'])
        op.create_index(
            'uq_graduation_override_one_open', 'graduation_override', ['user_id', 'course_id'],
            unique=True, postgresql_where=sa.text("status = 'pending'"),
        )


def downgrade() -> None:
    op.drop_table('graduation_override')
    for name, _ in reversed(NEW_CERTIFICATE_COLUMNS):
        op.drop_column('certificateuser', name)
