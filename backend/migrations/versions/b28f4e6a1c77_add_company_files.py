"""add company files

Revision ID: b28f4e6a1c77
Revises: e27a1c5d9b04
Create Date: 2026-12-16 23:00:00
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "b28f4e6a1c77"
down_revision = "e27a1c5d9b04"
branch_labels = None
depends_on = None


def _common() -> list:
    now = sa.text("now()")
    return [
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
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=now, nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=now, nullable=False),
    ]


def upgrade():
    op.create_table(
        "company_files",
        sa.Column("seq", sa.BigInteger(), sa.Identity(always=False), nullable=False),
        *_common(),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column(
            "kind",
            sa.Enum(
                "pdf",
                "txt",
                "md",
                "csv",
                name="file_kind",
                native_enum=False,
                create_constraint=True,
                length=16,
            ),
            nullable=False,
        ),
        sa.Column("size", sa.Integer(), nullable=False),
        sa.Column("department_key", sa.String(length=64), nullable=True),
        sa.Column("ai_may_read", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("content", sa.LargeBinary(), nullable=False),
        sa.ForeignKeyConstraint(
            ["company_id"], ["companies.id"], name=op.f("fk_company_files_company_id_companies")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_company_files")),
        sa.UniqueConstraint("seq", name=op.f("uq_company_files_seq")),
    )
    op.create_index(op.f("ix_company_files_company_id"), "company_files", ["company_id"])
    op.create_table(
        "company_file_pieces",
        *_common(),
        sa.Column("file_id", sa.Uuid(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column(
            "words",
            postgresql.TSVECTOR(),
            sa.Computed("to_tsvector('simple', text)", persisted=True),
            nullable=True,
        ),
        sa.ForeignKeyConstraint(
            ["company_id"],
            ["companies.id"],
            name=op.f("fk_company_file_pieces_company_id_companies"),
        ),
        sa.ForeignKeyConstraint(
            ["file_id"],
            ["company_files.id"],
            name=op.f("fk_company_file_pieces_file_id_company_files"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_company_file_pieces")),
    )
    pieces = "company_file_pieces"
    op.create_index(op.f("ix_company_file_pieces_company_id"), pieces, ["company_id"])
    op.create_index(op.f("ix_company_file_pieces_file_id"), pieces, ["file_id"])
    op.create_index("ix_company_file_pieces_words", pieces, ["words"], postgresql_using="gin")


def downgrade():
    op.drop_table("company_file_pieces")
    op.drop_table("company_files")
