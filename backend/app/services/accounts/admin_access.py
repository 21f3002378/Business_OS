"""Who is an admin, and the second step of their login (sprint 13).

An admin is made only by a command on the server (``make-admin``). It gives the login the role
``admin`` and a secret for an authenticator app. Each time, after the password, the admin also
gives the code of the app; that stays valid for a few hours of this session, and a code works once.
"""

from __future__ import annotations

import hashlib
import time

from flask import current_app, session
from flask_security import current_user
from flask_security.totp import Totp
from sqlalchemy import select

from app.core.redis import get_redis
from app.extensions import db
from app.models.auth import Role, User

ROLE = "admin"
# After the code, the control room stays open for this long in one session
OPEN_FOR_SECONDS = 4 * 3600
KEY = "admin_ok_until"
STEP = 30
# Five wrong codes lock the codes of this login for a quarter of an hour
MOST_WRONG = 5
LOCKED_SECONDS = 900


def totp() -> Totp:
    """The maker and checker of codes. Made here: Flask-Security makes its own only when its
    two-factor login is on, and that is not used (the others log in as before)."""
    found = current_app.extensions.get("bos_totp")
    if found is None:
        found = Totp(
            current_app.config["SECURITY_TOTP_SECRETS"], current_app.config["SECURITY_TOTP_ISSUER"]
        )
        current_app.extensions["bos_totp"] = found
    return found


def has_role(user: User | None) -> bool:
    return bool(user and getattr(user, "is_authenticated", False) and user.has_role(ROLE))


def _mark(user: User) -> str:
    """What the session must carry: this login, its login key and its secret, not another's."""
    secret = hashlib.sha256((user.tf_totp_secret or "").encode()).hexdigest()[:16]
    return f"{user.id}:{user.fs_uniquifier}:{secret}"


def is_open() -> bool:
    """The login is an admin's, and gave the code lately in this session."""
    if not has_role(current_user):
        return False
    held = session.get(KEY)
    return (
        isinstance(held, list)
        and len(held) == 2
        and held[0] > time.time()
        and held[1] == _mark(current_user)
    )


def make_admin(user: User) -> tuple[str, str]:
    """Give the role and a new secret. Returns the address for the QR code and the key to type."""
    security = current_app.extensions["security"]
    role = db.session.scalar(select(Role).where(Role.name == ROLE))
    if role is None:
        role = security.datastore.create_role(name=ROLE, description="Looks at the whole app")
    security.datastore.add_role_to_user(user, role)
    secret = totp().generate_totp_secret()
    user.tf_totp_secret = secret
    user.tf_primary_method = "authenticator"
    db.session.commit()
    return (
        totp().get_totp_uri(user.email, secret),
        totp().get_totp_pretty_key(secret),
    )


def remove_admin(user: User) -> None:
    security = current_app.extensions["security"]
    role = db.session.scalar(select(Role).where(Role.name == ROLE))
    if role is not None:
        security.datastore.remove_role_from_user(user, role)
    user.tf_totp_secret = None
    user.tf_primary_method = None
    db.session.commit()


def check_code(user: User, code: str) -> bool:
    """True once for each code. A wrong one, or the same one again, is False."""
    if not has_role(user) or not user.tf_totp_secret:
        return False
    code = "".join(code.split())
    redis = get_redis()
    failed = f"bos:totp:fail:{user.id}"
    if int(redis.get(failed) or 0) >= MOST_WRONG:
        return False  # locked for a while: even a right code is refused
    if not totp().verify_totp(code, user.tf_totp_secret, user, window=STEP):
        if redis.incr(failed) == 1:
            redis.expire(failed, LOCKED_SECONDS)
        return False
    # Also the codes just before and after are valid: remember what was used
    used = redis.set(f"bos:totp:{user.id}:{code}", 1, nx=True, ex=STEP * 6)
    if not used:
        return False
    session[KEY] = [time.time() + OPEN_FOR_SECONDS, _mark(user)]
    return True


def close() -> None:
    session.pop(KEY, None)
