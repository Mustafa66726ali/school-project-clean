"""create archive tables (ArchiveBatch, ArchiveSnapshot)

Revision ID: 5c3a1e2b7d90
Revises: 0cbf6c4cd686
Create Date: 2025-09-02 18:14:30.000000

"""
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = '5c3a1e2b7d90'
down_revision = '0cbf6c4cd686'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'archive_batches',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('academic_year', sa.String(length=32), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('created_by_user_id', sa.Integer(), nullable=True),
        sa.Column('total_students', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('total_classes', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('total_revenues', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('total_expenses', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('notes', sa.Text(), nullable=True),
        sa.ForeignKeyConstraint(['created_by_user_id'], ['users.id']),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_archive_batches_created_at', 'archive_batches', ['created_at'])
    op.create_index('ix_archive_batches_academic_year', 'archive_batches', ['academic_year'])

    op.create_table(
        'archive_snapshots',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('batch_id', sa.Integer(), nullable=False),
        sa.Column('domain', sa.String(length=64), nullable=False),
        sa.Column('item_count', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('payload_json', sa.Text(), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['batch_id'], ['archive_batches.id'], name='fk_archive_snapshots_batch_id'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_archive_snapshots_batch_id', 'archive_snapshots', ['batch_id'])
    op.create_index('ix_archive_snapshots_domain', 'archive_snapshots', ['domain'])
    op.create_index('ix_archive_snapshots_created_at', 'archive_snapshots', ['created_at'])


def downgrade():
    op.drop_index('ix_archive_snapshots_created_at', table_name='archive_snapshots')
    op.drop_index('ix_archive_snapshots_domain', table_name='archive_snapshots')
    op.drop_index('ix_archive_snapshots_batch_id', table_name='archive_snapshots')
    op.drop_table('archive_snapshots')

    op.drop_index('ix_archive_batches_academic_year', table_name='archive_batches')
    op.drop_index('ix_archive_batches_created_at', table_name='archive_batches')
    op.drop_table('archive_batches')
