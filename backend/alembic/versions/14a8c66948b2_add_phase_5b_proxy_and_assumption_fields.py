"""Add Phase 5B proxy and assumption fields

Revision ID: 14a8c66948b2
Revises: 981ab02e22ca
Create Date: 2026-09-26 23:07:08.823660

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '14a8c66948b2'
down_revision: Union[str, Sequence[str], None] = '981ab02e22ca'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    with op.batch_alter_table('process_activities', schema=None) as batch_op:
        batch_op.add_column(sa.Column('proxy_factor_value', sa.Float(), nullable=True))
        batch_op.add_column(sa.Column('proxy_factor_unit', sa.String(), nullable=True))
        batch_op.add_column(sa.Column('assumptions', sa.String(), nullable=True))


def downgrade() -> None:
    """Downgrade schema."""
    with op.batch_alter_table('process_activities', schema=None) as batch_op:
        batch_op.drop_column('assumptions')
        batch_op.drop_column('proxy_factor_unit')
        batch_op.drop_column('proxy_factor_value')
