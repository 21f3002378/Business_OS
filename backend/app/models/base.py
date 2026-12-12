"""Columns shared by every business table (design-v3 section 4)."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import BigInteger, DateTime, Enum, ForeignKey, Identity, func, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, declared_attr, mapped_column

DATA_ORIGINS = ("generated", "imported", "entered", "system")
# Who caused something: a logged-in user, an employee (member) or the system
ACTOR_KINDS = ("user", "member", "system")


def check_enum(name: str, *values: str, length: int = 16) -> Enum:
    """A string column limited to ``values`` by a CHECK constraint (no PostgreSQL enum type)."""
    return Enum(*values, name=name, native_enum=False, create_constraint=True, length=length)


def jsonb_column(*, nullable: bool = False) -> Any:
    """A JSONB column; non-null columns default to an empty object."""
    if nullable:
        return mapped_column(JSONB, nullable=True)
    return mapped_column(JSONB, nullable=False, default=dict, server_default=text("'{}'::jsonb"))


def sequence_column() -> Any:
    """The order rows were written in. Rows of one transaction share ``created_at``."""
    return mapped_column(BigInteger, Identity(), nullable=False, unique=True)


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )


class EntityMixin(TimestampMixin):
    """UUID id, timestamps, data origin and template-defined extra fields."""

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    data_origin: Mapped[str] = mapped_column(
        check_enum("data_origin", *DATA_ORIGINS), nullable=False, default="entered"
    )
    attributes: Mapped[dict[str, Any]] = jsonb_column()


class CompanyScoped(EntityMixin):
    """Mixin for every table whose rows belong to one company."""

    @declared_attr
    def company_id(cls) -> Mapped[uuid.UUID]:
        return mapped_column(ForeignKey("companies.id"), nullable=False, index=True)
