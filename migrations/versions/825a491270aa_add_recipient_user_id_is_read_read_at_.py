"""add recipient_user_id is_read read_at to messages

Revision ID: 825a491270aa
Revises: 8526dfc3f49e
Create Date: 2025-08-21 12:53:13.629597

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '825a491270aa'
down_revision = '8526dfc3f49e'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('messages', schema=None) as batch_op:
        batch_op.add_column(sa.Column('recipient_user_id', sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column('is_read', sa.Boolean(), nullable=True))
        batch_op.add_column(sa.Column('read_at', sa.DateTime(), nullable=True))
        batch_op.create_foreign_key(
            'fk_messages_recipient_user_id_users',
            'users',
            ['recipient_user_id'],
            ['id']
        )


def downgrade():
    with op.batch_alter_table('messages', schema=None) as batch_op:
        batch_op.drop_constraint('fk_messages_recipient_user_id_users', type_='foreignkey')
        batch_op.drop_column('read_at')
        batch_op.drop_column('is_read')
        batch_op.drop_column('recipient_user_id')
