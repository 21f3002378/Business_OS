"""Logins and global roles: Flask-Security's fsqla_v3 models (decision D8).

Tables ``user``, ``role`` and ``roles_users`` use integer ids and are managed by the
library. Company roles (owner, staff) live in ``memberships``.
"""

from __future__ import annotations

from typing import Any

from flask_security.models import fsqla_v3 as fsqla
from sqlalchemy.orm import Mapped, mapped_column

from app.extensions import db
from app.models.base import check_enum

LANGUAGES = ("en", "hi")

fsqla.FsModels.set_db_info(db)


class Role(db.Model, fsqla.FsRoleMixin):
    __tablename__ = "role"


class User(db.Model, fsqla.FsUserMixin):
    __tablename__ = "user"

    # The language of the daily pages (S20-02)
    language: Mapped[str] = mapped_column(
        check_enum("user_language", *LANGUAGES, length=2),
        nullable=False,
        default="en",
        server_default="en",
    )

    def get_security_payload(self) -> dict[str, Any]:
        """What Flask-Security returns about the user after login."""
        return {"id": self.id, "email": self.email}
