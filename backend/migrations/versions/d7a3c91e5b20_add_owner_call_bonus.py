"""add owner call bonus

Revision ID: d7a3c91e5b20
Revises: b426090c9456
Create Date: 2026-12-15 20:00:00.000000

"""

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = "d7a3c91e5b20"
down_revision = "b426090c9456"
branch_labels = None
depends_on = None


def upgrade():
    # More AI calls a day for one owner, up to an end date (sprint 14, D110). Both are empty
    # for everybody until the admin gives some.
    op.add_column("wallets", sa.Column("calls_bonus", sa.Integer(), nullable=True))
    op.add_column("wallets", sa.Column("calls_bonus_until", sa.Date(), nullable=True))


def downgrade():
    op.drop_column("wallets", "calls_bonus_until")
    op.drop_column("wallets", "calls_bonus")
