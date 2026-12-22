"""media: roles track and camera

Revision ID: c42a1b7d9e01
Revises: 76f8b807b840
Create Date: 2026-12-22 15:00:00.000000

Additive. An older version of the code would not read the new roles.
"""
from alembic import op

revision = 'c42a1b7d9e01'
down_revision = '76f8b807b840'
branch_labels = None
depends_on = None

OLD = "'unknown', 'main', 'extra', 'music', 'voice', 'logo', 'other'"
NEW = OLD + ", 'track', 'camera'"


def upgrade():
    op.drop_constraint(op.f('ck_media_files_media_role'), 'media_files', type_='check')
    op.create_check_constraint(op.f('ck_media_files_media_role'), 'media_files', f"role IN ({NEW})")


def downgrade():
    op.execute("UPDATE media_files SET role = 'other' WHERE role IN ('track', 'camera')")
    op.drop_constraint(op.f('ck_media_files_media_role'), 'media_files', type_='check')
    op.create_check_constraint(op.f('ck_media_files_media_role'), 'media_files', f"role IN ({OLD})")
