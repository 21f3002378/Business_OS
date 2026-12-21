"""workflow v2 storage

Revision ID: 808e6e616105
Revises: 2c47cbc9c4d5
Create Date: 2026-12-21 21:32:24.512328

"""
from alembic import op
import sqlalchemy as sa
import flask_security  # noqa: F401  (user columns use flask_security.datastore.AsaList)


# revision identifiers, used by Alembic.
revision = '808e6e616105'
down_revision = '2c47cbc9c4d5'
branch_labels = None
depends_on = None


OLD = (
    "status IN ('pending', 'ready', 'running', 'done', 'waiting_children', 'waiting_approval', "
    "'retry_scheduled', 'needs_help', 'failed', 'cancelled', 'given', 'started', 'handed_in', "
    "'sent_back', 'waiting_credits')"
)
NEW = OLD[:-1] + ", 'waiting', 'skipped')"


def upgrade():
    op.drop_constraint(op.f('ck_tasks_task_status'), 'tasks', type_='check')
    op.create_check_constraint(op.f('ck_tasks_task_status'), 'tasks', NEW)
    with op.batch_alter_table('playbook_runs', schema=None) as batch_op:
        batch_op.add_column(sa.Column('version', sa.Integer(), server_default='1', nullable=False))
        batch_op.add_column(sa.Column('part_id', sa.Uuid(), nullable=True))
        batch_op.create_index(batch_op.f('ix_playbook_runs_part_id'), ['part_id'], unique=False)
        batch_op.create_foreign_key('fk_playbook_runs_part_id_tasks', 'tasks', ['part_id'], ['id'])

    with op.batch_alter_table('tasks', schema=None) as batch_op:
        batch_op.add_column(sa.Column('part_kind', sa.Enum('work', 'job', 'wait', 'workflow', name='task_part_kind', native_enum=False, create_constraint=True, length=16), server_default='work', nullable=False))
        batch_op.add_column(sa.Column('wait_event', sa.String(length=64), nullable=True))
        batch_op.add_column(sa.Column('wait_subject', sa.String(length=200), nullable=True))
        batch_op.add_column(sa.Column('remind_on', sa.DateTime(timezone=True), nullable=True))
        batch_op.add_column(sa.Column('default_on', sa.DateTime(timezone=True), nullable=True))
        batch_op.create_index('ix_tasks_waits', ['company_id', 'wait_event', 'wait_subject'], unique=False, postgresql_where=sa.text("status = 'waiting'"))


def downgrade():
    op.drop_constraint(op.f('ck_tasks_task_status'), 'tasks', type_='check')
    op.execute("UPDATE tasks SET status = 'cancelled' WHERE status = 'skipped'")
    op.execute("UPDATE tasks SET status = 'needs_help' WHERE status = 'waiting'")
    op.create_check_constraint(op.f('ck_tasks_task_status'), 'tasks', OLD)
    with op.batch_alter_table('tasks', schema=None) as batch_op:
        batch_op.drop_index('ix_tasks_waits', postgresql_where=sa.text("status = 'waiting'"))
        batch_op.drop_column('default_on')
        batch_op.drop_column('remind_on')
        batch_op.drop_column('wait_subject')
        batch_op.drop_column('wait_event')
        batch_op.drop_column('part_kind')

    with op.batch_alter_table('playbook_runs', schema=None) as batch_op:
        batch_op.drop_constraint('fk_playbook_runs_part_id_tasks', type_='foreignkey')
        batch_op.drop_index(batch_op.f('ix_playbook_runs_part_id'))
        batch_op.drop_column('part_id')
        batch_op.drop_column('version')
