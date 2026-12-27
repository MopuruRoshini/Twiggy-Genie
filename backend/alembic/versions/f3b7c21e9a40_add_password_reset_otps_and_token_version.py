"""add password reset otps and token version

Revision ID: f3b7c21e9a40
Revises: d8e1044e1ac7
Create Date: 2026-12-27 13:10:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'f3b7c21e9a40'
down_revision: Union[str, None] = 'd8e1044e1ac7'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    insp = sa.inspect(bind)

    user_cols = {c['name'] for c in insp.get_columns('users')}
    if 'token_version' not in user_cols:
        op.add_column(
            'users',
            sa.Column('token_version', sa.Integer(), server_default='0', nullable=False),
        )

    if not insp.has_table('password_reset_otps'):
        op.create_table(
            'password_reset_otps',
            sa.Column('id', sa.String(length=36), nullable=False),
            sa.Column('user_id', sa.String(length=36), nullable=False),
            sa.Column('otp_hash', sa.String(length=255), nullable=False),
            sa.Column('reset_token_hash', sa.String(length=64), nullable=True),
            sa.Column('expires_at', sa.DateTime(timezone=True), nullable=False),
            sa.Column('reset_token_expires_at', sa.DateTime(timezone=True), nullable=True),
            sa.Column('verified_at', sa.DateTime(timezone=True), nullable=True),
            sa.Column('consumed_at', sa.DateTime(timezone=True), nullable=True),
            sa.Column('attempt_count', sa.Integer(), nullable=False, server_default='0'),
            sa.Column('max_attempts', sa.Integer(), nullable=False, server_default='5'),
            sa.Column('request_ip', sa.String(length=64), nullable=True),
            sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
            sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
            sa.PrimaryKeyConstraint('id'),
        )
        op.create_index(op.f('ix_password_reset_otps_user_id'), 'password_reset_otps', ['user_id'], unique=False)
        op.create_index(op.f('ix_password_reset_otps_reset_token_hash'), 'password_reset_otps', ['reset_token_hash'], unique=True)
        op.create_index(op.f('ix_password_reset_otps_expires_at'), 'password_reset_otps', ['expires_at'], unique=False)
        op.create_index(op.f('ix_password_reset_otps_created_at'), 'password_reset_otps', ['created_at'], unique=False)
        op.create_index('ix_password_reset_otps_user_created', 'password_reset_otps', ['user_id', 'created_at'], unique=False)


def downgrade() -> None:
    op.drop_index('ix_password_reset_otps_user_created', table_name='password_reset_otps')
    op.drop_index(op.f('ix_password_reset_otps_created_at'), table_name='password_reset_otps')
    op.drop_index(op.f('ix_password_reset_otps_expires_at'), table_name='password_reset_otps')
    op.drop_index(op.f('ix_password_reset_otps_reset_token_hash'), table_name='password_reset_otps')
    op.drop_index(op.f('ix_password_reset_otps_user_id'), table_name='password_reset_otps')
    op.drop_table('password_reset_otps')
    op.drop_column('users', 'token_version')
