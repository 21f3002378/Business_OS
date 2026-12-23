"""social plans and posts (sprint 46, S46-03): the month's plan of posts and its posts

Additive only: two new tables. Its down drops only these two tables.

Revision ID: b46d1c2a7e90
Revises: 5a3e91c07d2b
Create Date: 2026-12-23 14:00:00.000000

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision = 'b46d1c2a7e90'
down_revision = '5a3e91c07d2b'
branch_labels = None
depends_on = None


def _common():
    return [
        sa.Column('company_id', sa.Uuid(), nullable=False),
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('data_origin', sa.Enum('generated', 'imported', 'entered', 'system', name='data_origin', native_enum=False, create_constraint=True, length=16), nullable=False),
        sa.Column('attributes', postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text("'{}'::jsonb"), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    ]


def upgrade():
    op.create_table('social_plans',
    sa.Column('seq', sa.BigInteger(), sa.Identity(always=False), nullable=False),
    sa.Column('task_id', sa.Uuid(), nullable=True),
    sa.Column('month', sa.Date(), nullable=False),
    sa.Column('goals', postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text("'[]'::jsonb"), nullable=False),
    sa.Column('facts', postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text("'[]'::jsonb"), nullable=False),
    sa.Column('by_code', sa.Boolean(), server_default=sa.text('false'), nullable=False),
    sa.Column('state', sa.Enum('proposed', 'accepted', 'outdated', name='social_plan_state', native_enum=False, create_constraint=True, length=16), nullable=False),
    sa.Column('decided_by', sa.Integer(), nullable=True),
    sa.Column('decided_at', sa.DateTime(timezone=True), nullable=True),
    *_common(),
    sa.ForeignKeyConstraint(['company_id'], ['companies.id'], name=op.f('fk_social_plans_company_id_companies')),
    sa.ForeignKeyConstraint(['task_id'], ['tasks.id'], name=op.f('fk_social_plans_task_id_tasks')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_social_plans')),
    sa.UniqueConstraint('seq', name=op.f('uq_social_plans_seq'))
    )
    with op.batch_alter_table('social_plans', schema=None) as batch_op:
        batch_op.create_index('ix_social_plans_company_created', ['company_id', 'created_at'], unique=False)
        batch_op.create_index('ix_social_plans_company_state', ['company_id', 'state'], unique=False)
        batch_op.create_index(batch_op.f('ix_social_plans_company_id'), ['company_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_social_plans_task_id'), ['task_id'], unique=False)

    op.create_table('social_posts',
    sa.Column('seq', sa.BigInteger(), sa.Identity(always=False), nullable=False),
    sa.Column('plan_id', sa.Uuid(), nullable=False),
    sa.Column('platform', sa.String(length=30), nullable=False),
    sa.Column('format', sa.String(length=30), nullable=False),
    sa.Column('day', sa.Date(), nullable=False),
    sa.Column('at', sa.String(length=5), server_default='', nullable=False),
    sa.Column('material', postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text("'{}'::jsonb"), nullable=False),
    sa.Column('new_clip', sa.Boolean(), server_default=sa.text('false'), nullable=False),
    sa.Column('clip_file_id', sa.Uuid(), nullable=True),
    sa.Column('because', postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text("'[]'::jsonb"), nullable=False),
    sa.Column('texts', postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text("'{}'::jsonb"), nullable=False),
    sa.Column('texts_plain', sa.Boolean(), server_default=sa.text('false'), nullable=False),
    sa.Column('show_price', sa.Boolean(), server_default=sa.text('false'), nullable=False),
    sa.Column('state', sa.Enum('proposed', 'skipped', 'planned', 'waiting_for_clip', 'written', 'ready', 'posted', 'outdated', name='social_post_state', native_enum=False, create_constraint=True, length=20), nullable=False),
    sa.Column('posted_by', sa.Integer(), nullable=True),
    sa.Column('posted_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('posted_link', sa.String(length=300), nullable=True),
    sa.Column('numbers', postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text("'{}'::jsonb"), nullable=False),
    *_common(),
    sa.ForeignKeyConstraint(['clip_file_id'], ['media_files.id'], name=op.f('fk_social_posts_clip_file_id_media_files')),
    sa.ForeignKeyConstraint(['company_id'], ['companies.id'], name=op.f('fk_social_posts_company_id_companies')),
    sa.ForeignKeyConstraint(['plan_id'], ['social_plans.id'], name=op.f('fk_social_posts_plan_id_social_plans')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_social_posts')),
    sa.UniqueConstraint('seq', name=op.f('uq_social_posts_seq'))
    )
    with op.batch_alter_table('social_posts', schema=None) as batch_op:
        batch_op.create_index('ix_social_posts_company_created', ['company_id', 'created_at'], unique=False)
        batch_op.create_index('ix_social_posts_company_day', ['company_id', 'day'], unique=False)
        batch_op.create_index('ix_social_posts_company_state', ['company_id', 'state'], unique=False)
        batch_op.create_index(batch_op.f('ix_social_posts_company_id'), ['company_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_social_posts_plan_id'), ['plan_id'], unique=False)


def downgrade():
    with op.batch_alter_table('social_posts', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_social_posts_plan_id'))
        batch_op.drop_index(batch_op.f('ix_social_posts_company_id'))
        batch_op.drop_index('ix_social_posts_company_state')
        batch_op.drop_index('ix_social_posts_company_day')
        batch_op.drop_index('ix_social_posts_company_created')

    op.drop_table('social_posts')
    with op.batch_alter_table('social_plans', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_social_plans_task_id'))
        batch_op.drop_index(batch_op.f('ix_social_plans_company_id'))
        batch_op.drop_index('ix_social_plans_company_state')
        batch_op.drop_index('ix_social_plans_company_created')

    op.drop_table('social_plans')
