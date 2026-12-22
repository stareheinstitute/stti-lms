"""Administrator-chosen AI models and limits

Revision ID: c6e0a4b8d2f7
Revises: e8a3c6d1f5b9
Create Date: 2026-12-22 00:00:00.000000
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = 'c6e0a4b8d2f7'
down_revision: Union[str, None] = 'e8a3c6d1f5b9'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    if not sa.inspect(op.get_bind()).has_table('ai_model_settings'):
        op.create_table(
            'ai_model_settings',
            sa.Column('id', sa.Integer(), primary_key=True, autoincrement=False),
            sa.Column('primary_model', sa.String(length=200), nullable=True),
            sa.Column('fallback_models', sa.JSON(), nullable=False),
            sa.Column('daily_call_limit', sa.Integer(), nullable=True),
            sa.Column('per_user_daily_limit', sa.Integer(), nullable=True),
        )


def downgrade() -> None:
    if sa.inspect(op.get_bind()).has_table('ai_model_settings'):
        op.drop_table('ai_model_settings')
