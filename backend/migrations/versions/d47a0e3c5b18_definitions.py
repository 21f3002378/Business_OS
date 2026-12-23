"""definitions (sprint 47, S47-01): the versions of a company's own posts, workflows and lists

Additive only: one new table. Its down drops only this table.

Revision ID: d47a0e3c5b18
Revises: b46d1c2a7e90
Create Date: 2026-12-23 18:00:00.000000

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision = 'd47a0e3c5b18'
down_revision = 'b46d1c2a7e90'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table('definitions',
    sa.Column('seq', sa.BigInteger(), sa.Identity(always=False), nullable=False),
    sa.Column('kind', sa.Enum('post', 'workflow', 'steps', 'checklist', 'text', name='definition_kind', native_enum=False, create_constraint=True, length=16), nullable=False),
    sa.Column('key', sa.String(length=64), nullable=False),
    sa.Column('version', sa.Integer(), nullable=False),
    sa.Column('body', postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text("'{}'::jsonb"), nullable=False),
    sa.Column('state', sa.Enum('draft', 'probation', 'active', 'retired', name='definition_state', native_enum=False, create_constraint=True, length=16), nullable=False),
    sa.Column('based_on', sa.String(length=100), nullable=True),
    sa.Column('change', postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text("'[]'::jsonb"), nullable=False),
    sa.Column('exam', postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    sa.Column('made_by', sa.Integer(), nullable=True),
    sa.Column('company_id', sa.Uuid(), nullable=False),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('data_origin', sa.Enum('generated', 'imported', 'entered', 'system', name='data_origin', native_enum=False, create_constraint=True, length=16), nullable=False),
    sa.Column('attributes', postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text("'{}'::jsonb"), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.ForeignKeyConstraint(['company_id'], ['companies.id'], name=op.f('fk_definitions_company_id_companies')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_definitions')),
    sa.UniqueConstraint('company_id', 'kind', 'key', 'version', name=op.f('uq_definitions_company_id_kind_key_version')),
    sa.UniqueConstraint('seq', name=op.f('uq_definitions_seq'))
    )
    with op.batch_alter_table('definitions', schema=None) as batch_op:
        batch_op.create_index('ix_definitions_company_created', ['company_id', 'created_at'], unique=False)
        batch_op.create_index('ix_definitions_company_kind_key', ['company_id', 'kind', 'key'], unique=False)
        batch_op.create_index(batch_op.f('ix_definitions_company_id'), ['company_id'], unique=False)


def downgrade():
    with op.batch_alter_table('definitions', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_definitions_company_id'))
        batch_op.drop_index('ix_definitions_company_kind_key')
        batch_op.drop_index('ix_definitions_company_created')

    op.drop_table('definitions')
