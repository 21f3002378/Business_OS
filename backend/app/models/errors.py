"""What went wrong, with no text of the business in it (sprint 15, S15-04 and S15-09).

A server error keeps only the route pattern (``/companies/<uuid:company_id>/work``, never the
real address), the status and a number to find it in the log. A report from an owner also keeps
the page, the browser and the owner's own words. This table belongs to the app, like
``admin_log``, not to a company.
"""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from app.extensions import db
from app.models.base import check_enum, sequence_column

ERROR_KINDS = ("server", "report")


class ErrorNote(db.Model):
    __tablename__ = "errors"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    seq: Mapped[int] = sequence_column()
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=db.func.now(), index=True
    )
    kind: Mapped[str] = mapped_column(check_enum("error_kind", *ERROR_KINDS))
    route: Mapped[str | None] = mapped_column(String(160))
    status: Mapped[int | None] = mapped_column()
    request_id: Mapped[str | None] = mapped_column(String(32))
    user_id: Mapped[int | None] = mapped_column(ForeignKey("user.id"))
    # Only for a report: where the owner was, the browser, and the owner's own words
    page: Mapped[str | None] = mapped_column(String(160))
    browser: Mapped[str | None] = mapped_column(String(200))
    words: Mapped[str | None] = mapped_column(String(1000))
