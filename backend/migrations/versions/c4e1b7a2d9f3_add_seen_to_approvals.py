"""what was done without asking, and whether the owner saw it

Revision ID: c4e1b7a2d9f3
Revises: ab8e70377817
Create Date: 2026-12-14 12:10:00.000000

"""

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = "c4e1b7a2d9f3"
down_revision = "ab8e70377817"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("approvals", schema=None) as batch_op:
        batch_op.add_column(sa.Column("rule", sa.String(length=16), nullable=True))
        batch_op.add_column(sa.Column("seen_at", sa.DateTime(timezone=True), nullable=True))
    # Nothing is filled in for older requests: the owner is told about new work only


def downgrade():
    with op.batch_alter_table("approvals", schema=None) as batch_op:
        batch_op.drop_column("seen_at")
        batch_op.drop_column("rule")
