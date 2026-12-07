"""Add acquisition_status to DataRequirement

Revision ID: 8efe1e283394
Revises: a29a34f96e7b
Create Date: 2026-10-01 11:57:34.561334

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '8efe1e283394'
down_revision: Union[str, Sequence[str], None] = 'a29a34f96e7b'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    with op.batch_alter_table('data_requirements') as batch_op:
        batch_op.add_column(sa.Column('acquisition_status', sa.String(), nullable=True, server_default='AWAITING_PRIMARY_DATA'))

def downgrade() -> None:
    """Downgrade schema."""
    with op.batch_alter_table('data_requirements') as batch_op:
        batch_op.drop_column('acquisition_status')
