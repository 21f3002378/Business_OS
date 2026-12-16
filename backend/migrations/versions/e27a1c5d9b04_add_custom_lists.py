"""add custom lists

Revision ID: e27a1c5d9b04
Revises: 98613646c572
Create Date: 2026-12-16 18:00:00
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "e27a1c5d9b04"
down_revision = "98613646c572"
branch_labels = None
depends_on = None


def _common() -> list:
    return [
        sa.Column("seq", sa.BigInteger(), sa.Identity(always=False), nullable=False),
        sa.Column("company_id", sa.Uuid(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column(
            "data_origin",
            sa.Enum(
                "generated",
                "imported",
                "entered",
                "system",
                name="data_origin",
                native_enum=False,
                create_constraint=True,
                length=16,
            ),
            nullable=False,
        ),
        sa.Column(
            "attributes",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("archived_at", sa.DateTime(timezone=True), nullable=True),
    ]


def upgrade():
    op.create_table(
        "custom_lists",
        *_common(),
        sa.Column("name", sa.String(length=80), nullable=False),
        sa.Column(
            "definition",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column("version", sa.Integer(), server_default="1", nullable=False),
        sa.ForeignKeyConstraint(
            ["company_id"], ["companies.id"], name=op.f("fk_custom_lists_company_id_companies")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_custom_lists")),
        sa.UniqueConstraint("seq", name=op.f("uq_custom_lists_seq")),
    )
    op.create_index(op.f("ix_custom_lists_company_id"), "custom_lists", ["company_id"])
    op.create_table(
        "custom_rows",
        *_common(),
        sa.Column("list_id", sa.Uuid(), nullable=False),
        sa.Column(
            "data",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["company_id"], ["companies.id"], name=op.f("fk_custom_rows_company_id_companies")
        ),
        sa.ForeignKeyConstraint(
            ["list_id"], ["custom_lists.id"], name=op.f("fk_custom_rows_list_id_custom_lists")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_custom_rows")),
        sa.UniqueConstraint("seq", name=op.f("uq_custom_rows_seq")),
    )
    op.create_index(op.f("ix_custom_rows_company_id"), "custom_rows", ["company_id"])
    op.create_index(op.f("ix_custom_rows_list_id"), "custom_rows", ["list_id"])


def downgrade():
    op.drop_table("custom_rows")
    op.drop_table("custom_lists")
