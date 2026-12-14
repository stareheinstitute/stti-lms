"""Assignment due_at, per-learner extensions and late hand-in columns

Revision ID: d7f2b5c9e4a8
Revises: c6e1a4b8d3f7
Create Date: 2026-12-14 00:00:00.000000

Old due dates were free text. Each readable one is converted to a real moment;
the ones that cannot be read are printed at the end and left without a
deadline, so nobody is locked out by a value nobody can interpret.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = 'd7f2b5c9e4a8'
down_revision: Union[str, None] = 'c6e1a4b8d3f7'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _columns(inspector, table: str) -> set[str]:
    return {c['name'] for c in inspector.get_columns(table)}


def upgrade() -> None:
    connection = op.get_bind()
    inspector = sa.inspect(connection)
    if 'due_at' not in _columns(inspector, 'assignment'):
        op.add_column('assignment', sa.Column('due_at', sa.DateTime(timezone=True), nullable=True))
    for column in ('late_minutes', 'late_penalty_percent'):
        if column not in _columns(inspector, 'assignmentusersubmission'):
            op.add_column('assignmentusersubmission', sa.Column(column, sa.Integer(), nullable=True))
    if not inspector.has_table('assignment_extension'):
        op.create_table(
            'assignment_extension',
            sa.Column('id', sa.Integer(), primary_key=True),
            sa.Column('assignment_id', sa.Integer(), sa.ForeignKey('assignment.id', ondelete='CASCADE'), nullable=False),
            sa.Column('user_id', sa.Integer(), sa.ForeignKey('user.id', ondelete='CASCADE'), nullable=False),
            sa.Column('extended_until', sa.DateTime(timezone=True), nullable=False),
            sa.Column('reason', sa.String(length=500), nullable=False),
            sa.Column('granted_by', sa.Integer(), sa.ForeignKey('user.id', ondelete='SET NULL'), nullable=True),
            sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
            sa.UniqueConstraint('assignment_id', 'user_id', name='uq_assignment_extension_assignment_user'),
        )
        op.create_index('ix_assignment_extension_assignment_id', 'assignment_extension', ['assignment_id'])
    _convert_due_dates(connection)


def _convert_due_dates(connection) -> None:
    from src.services.courses.activities.lateness import convert_legacy_due_dates

    rows = connection.execute(sa.text("SELECT id, due_date FROM assignment WHERE due_date IS NOT NULL AND due_at IS NULL")).fetchall()
    converted, unreadable = convert_legacy_due_dates((row[0], row[1]) for row in rows)
    for assignment_id, due_at in converted.items():
        connection.execute(sa.text("UPDATE assignment SET due_at = :due WHERE id = :id"), {"due": due_at, "id": assignment_id})
    print(f"due_at: converted {len(converted)} due dates")
    for assignment_id, raw in unreadable:
        print(f"due_at: assignment {assignment_id} has an unreadable due date {raw!r}; it has no deadline")


def downgrade() -> None:
    op.drop_table('assignment_extension')
    op.drop_column('assignmentusersubmission', 'late_penalty_percent')
    op.drop_column('assignmentusersubmission', 'late_minutes')
    op.drop_column('assignment', 'due_at')
