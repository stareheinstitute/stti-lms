"""Categories for courses and paths

Revision ID: c4t3g0r1e5a6
Revises: j0b5t1c2k3q4
Create Date: 2026-12-10 00:00:00.000000
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = 'c4t3g0r1e5a6'
down_revision: Union[str, None] = 'j0b5t1c2k3q4'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    if not inspector.has_table('category'):
        op.create_table(
            'category',
            sa.Column('id', sa.Integer(), primary_key=True),
            sa.Column('org_id', sa.BigInteger(), sa.ForeignKey('organization.id', ondelete='CASCADE'), nullable=False),
            sa.Column('name', sa.String(length=80), nullable=False),
            sa.Column('slug', sa.String(length=80), nullable=False),
            sa.Column('position', sa.Integer(), nullable=False),
            sa.Column('archived', sa.Boolean(), nullable=False),
        )
        op.create_index('uq_category_org_slug', 'category', ['org_id', 'slug'], unique=True)
    for table, owner in (('course_category', 'course'), ('path_category', 'path')):
        if inspector.has_table(table):
            continue
        op.create_table(
            table,
            sa.Column(f'{owner}_id', sa.Integer(), sa.ForeignKey(f'{owner}.id', ondelete='CASCADE'), primary_key=True),
            sa.Column('category_id', sa.Integer(), sa.ForeignKey('category.id', ondelete='CASCADE'), primary_key=True),
        )
        op.create_index(f'ix_{table}_category_id', table, ['category_id'])


def downgrade() -> None:
    op.drop_table('path_category')
    op.drop_table('course_category')
    op.drop_table('category')
