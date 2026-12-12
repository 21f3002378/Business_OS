"""Logins and global roles: Flask-Security's fsqla_v3 models (decision D8).

Tables ``user``, ``role`` and ``roles_users`` use integer ids and are managed by the
library. Company roles (owner, staff) live in ``memberships``.
"""

from __future__ import annotations

from typing import Any

from flask_security.models import fsqla_v3 as fsqla

from app.extensions import db

fsqla.FsModels.set_db_info(db)


class Role(db.Model, fsqla.FsRoleMixin):
    __tablename__ = "role"


class User(db.Model, fsqla.FsUserMixin):
    __tablename__ = "user"

    def get_security_payload(self) -> dict[str, Any]:
        """What Flask-Security returns about the user after login."""
        return {"id": self.id, "email": self.email}
