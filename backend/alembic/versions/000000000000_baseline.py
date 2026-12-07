"""baseline

Revision ID: 000000000000
Revises: 
Create Date: 2026-09-30 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '000000000000'
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table('users',
        sa.Column('id', sa.String(), nullable=False),
        sa.Column('email', sa.String(), nullable=True),
        sa.Column('role', sa.String(), nullable=True),
        sa.PrimaryKeyConstraint('id')
    )
    
    op.create_table('calculation_sessions',
        sa.Column('id', sa.String(), nullable=False),
        sa.Column('user_id', sa.String(), nullable=True),
        sa.Column('product_name', sa.String(), nullable=True),
        sa.Column('status', sa.String(), nullable=True),
        sa.Column('current_state_json', sa.String(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=True),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ),
        sa.PrimaryKeyConstraint('id')
    )
    
    op.create_table('functional_units',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('session_id', sa.String(), nullable=True),
        sa.Column('unit', sa.String(), nullable=True),
        sa.Column('quantity', sa.Float(), nullable=True),
        sa.ForeignKeyConstraint(['session_id'], ['calculation_sessions.id'], ),
        sa.PrimaryKeyConstraint('id')
    )
    
    op.create_table('system_boundaries',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('session_id', sa.String(), nullable=True),
        sa.Column('scope', sa.String(), nullable=True),
        sa.ForeignKeyConstraint(['session_id'], ['calculation_sessions.id'], ),
        sa.PrimaryKeyConstraint('id')
    )
    
    op.create_table('lifecycle_stages',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('session_id', sa.String(), nullable=True),
        sa.Column('name', sa.String(), nullable=True),
        sa.Column('order_index', sa.Integer(), nullable=True),
        sa.ForeignKeyConstraint(['session_id'], ['calculation_sessions.id'], ),
        sa.PrimaryKeyConstraint('id')
    )
    
    op.create_table('emission_factors',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('name', sa.String(), nullable=True),
        sa.Column('category', sa.String(), nullable=True),
        sa.Column('activity_type', sa.String(), nullable=True),
        sa.Column('value', sa.Float(), nullable=True),
        sa.Column('unit', sa.String(), nullable=True),
        sa.Column('geography', sa.String(), nullable=True),
        sa.Column('source', sa.String(), nullable=True),
        sa.Column('dataset', sa.String(), nullable=True),
        sa.Column('dataset_version', sa.String(), nullable=True),
        sa.Column('publication_year', sa.Integer(), nullable=True),
        sa.Column('methodology', sa.String(), nullable=True),
        sa.Column('data_quality', sa.String(), nullable=True),
        sa.Column('provenance', sa.String(), nullable=True),
        sa.Column('validity_period', sa.String(), nullable=True),
        sa.PrimaryKeyConstraint('id')
    )
    
    op.create_table('process_activities',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('stage_id', sa.Integer(), nullable=True),
        sa.Column('name', sa.String(), nullable=True),
        sa.Column('data_type', sa.String(), nullable=True),
        sa.Column('quantity', sa.Float(), nullable=True),
        sa.Column('unit', sa.String(), nullable=True),
        sa.Column('provenance_notes', sa.String(), nullable=True),
        sa.Column('emission_factor_id', sa.Integer(), nullable=True),
        sa.ForeignKeyConstraint(['emission_factor_id'], ['emission_factors.id'], ),
        sa.ForeignKeyConstraint(['stage_id'], ['lifecycle_stages.id'], ),
        sa.PrimaryKeyConstraint('id')
    )
    
    op.create_table('emission_results',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('activity_id', sa.Integer(), nullable=True),
        sa.Column('calculated_co2e', sa.Float(), nullable=True),
        sa.Column('formula_used', sa.String(), nullable=True),
        sa.ForeignKeyConstraint(['activity_id'], ['process_activities.id'], ),
        sa.PrimaryKeyConstraint('id')
    )


def downgrade() -> None:
    op.drop_table('emission_results')
    op.drop_table('process_activities')
    op.drop_table('emission_factors')
    op.drop_table('lifecycle_stages')
    op.drop_table('system_boundaries')
    op.drop_table('functional_units')
    op.drop_table('calculation_sessions')
    op.drop_table('users')
