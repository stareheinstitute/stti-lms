"""AI providers with encrypted keys, and the chosen provider

Revision ID: d1f4b7a9c3e8
Revises: c6e0a4b8d2f7
Create Date: 2026-12-31 00:00:00.000000
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = 'd1f4b7a9c3e8'
down_revision: Union[str, None] = 'c6e0a4b8d2f7'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    if not inspector.has_table('ai_provider'):
        op.create_table(
            'ai_provider',
            sa.Column('id', sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column('slug', sa.String(length=40), nullable=False),
            sa.Column('label', sa.String(length=80), nullable=False),
            sa.Column('kind', sa.String(length=24), nullable=False),
            sa.Column('base_url', sa.String(length=500), nullable=True),
            sa.Column('encrypted_api_key', sa.Text(), nullable=True),
            sa.Column('models', sa.JSON(), nullable=False),
            sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
            sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index('ix_ai_provider_slug', 'ai_provider', ['slug'], unique=True)
    columns = {c['name'] for c in inspector.get_columns('ai_model_settings')}
    if 'provider_id' not in columns:
        with op.batch_alter_table('ai_model_settings') as batch:
            batch.add_column(sa.Column('provider_id', sa.Integer(), nullable=True))
            batch.create_foreign_key(
                'fk_ai_model_settings_provider', 'ai_provider', ['provider_id'], ['id'], ondelete='SET NULL'
            )


def downgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    if 'provider_id' in {c['name'] for c in inspector.get_columns('ai_model_settings')}:
        with op.batch_alter_table('ai_model_settings') as batch:
            batch.drop_constraint('fk_ai_model_settings_provider', type_='foreignkey')
            batch.drop_column('provider_id')
    if inspector.has_table('ai_provider'):
        op.drop_table('ai_provider')
