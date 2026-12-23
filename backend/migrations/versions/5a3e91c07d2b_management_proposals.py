"""management proposals (sprint 45, S45-05): the cards of the weekly look

Additive only: one new table. Its down drops only this table.

Revision ID: 5a3e91c07d2b
Revises: 1758592a04ec
Create Date: 2026-12-23 10:00:00.000000

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision = '5a3e91c07d2b'
down_revision = '1758592a04ec'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table('management_proposals',
    sa.Column('seq', sa.BigInteger(), sa.Identity(always=False), nullable=False),
    sa.Column('task_id', sa.Uuid(), nullable=True),
    sa.Column('week_of', sa.Date(), nullable=False),
    sa.Column('kind', sa.Enum('add_team', 'add_post', 'switch_on', 'switch_off', 'change_setting', name='management_proposal_kind', native_enum=False, create_constraint=True, length=20), nullable=False),
    sa.Column('target', sa.String(length=120), nullable=False),
    sa.Column('value', postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    sa.Column('title', sa.String(length=200), nullable=False),
    sa.Column('reasons', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.Column('credits_a_month', sa.Integer(), nullable=True),
    sa.Column('by_code', sa.Boolean(), server_default=sa.text('false'), nullable=False),
    sa.Column('state', sa.Enum('open', 'done', 'not_now', 'outdated', name='management_proposal_state', native_enum=False, create_constraint=True, length=16), nullable=False),
    sa.Column('decided_by', sa.Integer(), nullable=True),
    sa.Column('decided_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('outcome', postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    sa.Column('company_id', sa.Uuid(), nullable=False),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('data_origin', sa.Enum('generated', 'imported', 'entered', 'system', name='data_origin', native_enum=False, create_constraint=True, length=16), nullable=False),
    sa.Column('attributes', postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text("'{}'::jsonb"), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.ForeignKeyConstraint(['company_id'], ['companies.id'], name=op.f('fk_management_proposals_company_id_companies')),
    sa.ForeignKeyConstraint(['task_id'], ['tasks.id'], name=op.f('fk_management_proposals_task_id_tasks')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_management_proposals')),
    sa.UniqueConstraint('seq', name=op.f('uq_management_proposals_seq'))
    )
    with op.batch_alter_table('management_proposals', schema=None) as batch_op:
        batch_op.create_index('ix_management_proposals_company_created', ['company_id', 'created_at'], unique=False)
        batch_op.create_index('ix_management_proposals_company_state', ['company_id', 'state'], unique=False)
        batch_op.create_index(batch_op.f('ix_management_proposals_company_id'), ['company_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_management_proposals_task_id'), ['task_id'], unique=False)


def downgrade():
    with op.batch_alter_table('management_proposals', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_management_proposals_task_id'))
        batch_op.drop_index(batch_op.f('ix_management_proposals_company_id'))
        batch_op.drop_index('ix_management_proposals_company_state')
        batch_op.drop_index('ix_management_proposals_company_created')

    op.drop_table('management_proposals')
