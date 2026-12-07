"""Add conversations, messages, document_chunks and pgvector

Revision ID: 106aa11a33b2
Revises: 8efe1e283394
Create Date: 2026-10-01 16:04:53.402361

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from pgvector.sqlalchemy import Vector

# revision identifiers, used by Alembic.
revision: str = '106aa11a33b2'
down_revision: Union[str, Sequence[str], None] = '8efe1e283394'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

def upgrade() -> None:
    # 1. Enable pgvector
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")

    # 2. Conversations table
    op.create_table('conversations',
        sa.Column('id', sa.String(), nullable=False),
        sa.Column('user_id', sa.String(), nullable=True),
        sa.Column('title', sa.String(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=True),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_conversations_id'), 'conversations', ['id'], unique=False)

    # 3. Messages table
    op.create_table('messages',
        sa.Column('id', sa.String(), nullable=False),
        sa.Column('conversation_id', sa.String(), nullable=True),
        sa.Column('role', sa.String(), nullable=True),
        sa.Column('content', sa.String(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=True),
        sa.ForeignKeyConstraint(['conversation_id'], ['conversations.id'], ),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_messages_id'), 'messages', ['id'], unique=False)

    # 4. Document Chunks table for RAG
    op.create_table('document_chunks',
        sa.Column('id', sa.String(), nullable=False),
        sa.Column('version_id', sa.String(), nullable=True),
        sa.Column('page_number', sa.Integer(), nullable=True),
        sa.Column('section_title', sa.String(), nullable=True),
        sa.Column('text_content', sa.String(), nullable=True),
        sa.Column('embedding', Vector(768), nullable=True),
        sa.Column('embedding_model', sa.String(), nullable=True),
        sa.ForeignKeyConstraint(['version_id'], ['document_versions.id'], ),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_document_chunks_id'), 'document_chunks', ['id'], unique=False)

    # 5. Add conversation_id to calculation_sessions
    op.add_column('calculation_sessions', sa.Column('conversation_id', sa.String(), nullable=True))
    op.create_foreign_key('fk_calc_session_conversation', 'calculation_sessions', 'conversations', ['conversation_id'], ['id'])


def downgrade() -> None:
    op.drop_constraint('fk_calc_session_conversation', 'calculation_sessions', type_='foreignkey')
    op.drop_column('calculation_sessions', 'conversation_id')
    op.drop_index(op.f('ix_document_chunks_id'), table_name='document_chunks')
    op.drop_table('document_chunks')
    op.drop_index(op.f('ix_messages_id'), table_name='messages')
    op.drop_table('messages')
    op.drop_index(op.f('ix_conversations_id'), table_name='conversations')
    op.drop_table('conversations')
    op.execute("DROP EXTENSION IF EXISTS vector")
