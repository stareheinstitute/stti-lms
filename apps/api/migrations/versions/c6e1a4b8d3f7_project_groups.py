"""Project groups and group hand-ins

Revision ID: c6e1a4b8d3f7
Revises: b5d9f3a7c2e8
Create Date: 2026-12-14 00:00:00.000000
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = 'c6e1a4b8d3f7'
down_revision: Union[str, None] = 'b5d9f3a7c2e8'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _columns(inspector, table: str) -> set[str]:
    return {c['name'] for c in inspector.get_columns(table)}


def upgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    if not inspector.has_table('project_group'):
        op.create_table(
            'project_group',
            sa.Column('id', sa.Integer(), primary_key=True),
            sa.Column('org_id', sa.BigInteger(), sa.ForeignKey('organization.id', ondelete='CASCADE'), nullable=False),
            sa.Column('class_id', sa.Integer(), sa.ForeignKey('teaching_class.id', ondelete='CASCADE'), nullable=False),
            sa.Column('group_uuid', sa.String(length=64), nullable=False),
            sa.Column('name', sa.String(length=120), nullable=False),
        )
        op.create_index('ix_project_group_org_id', 'project_group', ['org_id'])
        op.create_index('ix_project_group_class_id', 'project_group', ['class_id'])
        op.create_index('ix_project_group_group_uuid', 'project_group', ['group_uuid'], unique=True)
    if not inspector.has_table('project_group_member'):
        op.create_table(
            'project_group_member',
            sa.Column('group_id', sa.Integer(), sa.ForeignKey('project_group.id', ondelete='CASCADE'), primary_key=True),
            sa.Column('user_id', sa.Integer(), sa.ForeignKey('user.id', ondelete='CASCADE'), primary_key=True),
            sa.Column('class_id', sa.Integer(), sa.ForeignKey('teaching_class.id', ondelete='CASCADE'), nullable=False),
            sa.UniqueConstraint('class_id', 'user_id', name='uq_project_group_member_class_user'),
        )
        op.create_index('ix_project_group_member_user_id', 'project_group_member', ['user_id'])
    if not inspector.has_table('group_submission'):
        op.create_table(
            'group_submission',
            sa.Column('id', sa.Integer(), primary_key=True),
            sa.Column('assignment_id', sa.Integer(), sa.ForeignKey('assignment.id', ondelete='CASCADE'), nullable=False),
            sa.Column('group_id', sa.Integer(), sa.ForeignKey('project_group.id', ondelete='CASCADE'), nullable=False),
            sa.Column('submitted_by', sa.Integer(), sa.ForeignKey('user.id', ondelete='CASCADE'), nullable=False),
            sa.Column('member_ids', sa.JSON(), nullable=False),
            sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
            sa.UniqueConstraint('assignment_id', 'group_id', name='uq_group_submission_assignment_group'),
        )
        op.create_index('ix_group_submission_assignment_id', 'group_submission', ['assignment_id'])
    if 'group_mode' not in _columns(inspector, 'assignment'):
        op.add_column('assignment', sa.Column('group_mode', sa.Boolean(), nullable=True, server_default=sa.false()))
    if 'group_submission_id' not in _columns(inspector, 'assignmentusersubmission'):
        op.add_column('assignmentusersubmission', sa.Column('group_submission_id', sa.Integer(), nullable=True))
        op.create_index('ix_assignmentusersubmission_group_submission_id', 'assignmentusersubmission', ['group_submission_id'])


def downgrade() -> None:
    op.drop_index('ix_assignmentusersubmission_group_submission_id', table_name='assignmentusersubmission')
    op.drop_column('assignmentusersubmission', 'group_submission_id')
    op.drop_column('assignment', 'group_mode')
    op.drop_table('group_submission')
    op.drop_table('project_group_member')
    op.drop_table('project_group')
