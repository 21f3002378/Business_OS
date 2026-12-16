"""Who was there on which day (S18-07). One row for a person and a day."""

from __future__ import annotations

import uuid
from datetime import date

from sqlalchemy import Date, ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.extensions import db
from app.models.base import CompanyScoped, check_enum

ATTENDANCE_KINDS = ("present", "absent", "half_day", "leave")


class AttendanceDay(CompanyScoped, db.Model):
    __tablename__ = "attendance_days"
    __table_args__ = (UniqueConstraint("company_id", "member_id", "day"),)

    member_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("members.id"), nullable=False, index=True
    )
    day: Mapped[date] = mapped_column(Date, nullable=False)
    kind: Mapped[str] = mapped_column(check_enum("attendance_kind", *ATTENDANCE_KINDS))
    note: Mapped[str] = mapped_column(String(200), nullable=False, default="", server_default="")
    by_user_id: Mapped[int] = mapped_column(ForeignKey("user.id"), nullable=False)
