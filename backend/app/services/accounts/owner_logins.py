"""Owner logins, made and blocked from the control room (S14-17).

An admin makes a login for an owner and gets a one-time link to send. The owner opens it and
chooses the password: nobody else ever knows it. The link is valid 48 hours and works once
(the pattern of the join links in ``invitations.py``). A "new password" is the same kind of
link for a login that exists. A blocked login cannot log in, its sessions end, and the AI
employees of its companies stop (paused, not deleted); unblocking lets exactly those go on.
"""

from __future__ import annotations

import secrets
import uuid
from datetime import timedelta

from flask import current_app
from flask_security import hash_password
from sqlalchemy import select, update

from app.core.errors import AppError, NotFoundError, ValidationFailedError
from app.core.history import Actor
from app.core.transaction import transaction
from app.extensions import db
from app.models.admin import AdminLog
from app.models.auth import User
from app.models.company import Membership
from app.models.invitation import Invitation
from app.models.org import Member
from app.services.accounts import admin_log, invitations
from app.services.accounts.users import get_user_by_email
from app.services.company import employees
from app.services.work.tasks import now_utc

LIFETIME = timedelta(hours=48)
BLOCKED = "login.blocked"


def is_owner_login(user_id: int) -> bool:
    """Owns a company, or was made in the control room and has not made one yet."""
    owns = select(Membership.id).where(Membership.user_id == user_id, Membership.role == "owner")
    made = select(Invitation.id).where(Invitation.user_id == user_id, Invitation.kind == "owner")
    return db.session.scalar(owns.limit(1)) is not None or (
        db.session.scalar(made.limit(1)) is not None
    )


def _link(user: User, admin_id: int) -> str:
    """Open links of this login stop; the new one is returned (only its hash is saved)."""
    db.session.execute(
        update(Invitation)
        .where(
            Invitation.user_id == user.id,
            Invitation.kind == "owner",
            Invitation.used_at.is_(None),
            Invitation.revoked_at.is_(None),
        )
        .values(revoked_at=now_utc())
    )
    row, token = invitations.make_link(
        kind="owner",
        company_id=None,
        member=None,
        user_id=user.id,
        created_by=admin_id,
        lifetime=LIFETIME,
    )
    admin_log.write(
        admin_id, "owner.link_made", target="user", target_id=user.id, details={"id": row.id}
    )
    return token


def make(email: str, *, admin_id: int) -> tuple[User, str]:
    """A new login nobody can use yet (its password is a random one nobody knows)."""
    security = current_app.extensions["security"]
    try:
        clean = security._mail_util.validate(email.strip())
    except ValueError as error:
        raise ValidationFailedError(
            "That email address does not look valid.",
            fields=[{"field": "email", "message": str(error)}],
        ) from error
    if get_user_by_email(clean) is not None:
        raise AppError("A login with this email exists already.", code="user_exists", status=409)
    with transaction():
        user = security.datastore.create_user(
            email=clean, password=hash_password(secrets.token_urlsafe(32)), active=True
        )
        db.session.flush()
        admin_log.write(admin_id, "owner.made", target="user", target_id=user.id)
        token = _link(user, admin_id)
    return user, token


def register(email: str, password: str) -> User:
    """An owner makes their own login, only while the admin has opened registration.

    Same rules for the email and the password as everywhere. The login counts as an owner login
    (a used invitation of its own), so the first page is "Set up your company".
    """
    from app.services.accounts import app_settings
    from app.services.accounts.users import create_user

    if not app_settings.get("registration_open"):
        raise NotFoundError()
    user = create_user(email, password)
    with transaction():
        db.session.add(
            Invitation(
                kind="owner",
                user_id=user.id,
                token_hash=secrets.token_hex(32),
                expires_at=now_utc(),
                used_at=now_utc(),
                created_by_id=user.id,
            )
        )
    return user


def new_password_link(user_id: int, *, admin_id: int) -> str:
    with transaction():
        user = _owner(user_id)
        return _link(user, admin_id)


def _owner(user_id: int) -> User:
    user = db.session.get(User, user_id)
    if user is None or not is_owner_login(user_id):
        raise NotFoundError()
    return user


def block(user_id: int, *, admin_id: int) -> None:
    if user_id == admin_id:
        raise AppError("You cannot block your own login.", code="not_yourself", status=409)
    security = current_app.extensions["security"]
    with transaction():
        user = _owner(user_id)
        if not user.active:
            return
        owned = select(Membership.company_id).where(
            Membership.user_id == user_id, Membership.role == "owner"
        )
        stopped: list[uuid.UUID] = []
        working = db.session.scalars(
            select(Member).where(
                Member.company_id.in_(owned),
                Member.kind == "ai",
                Member.status.in_(("probation", "active")),
            )
        ).all()
        for member in working:
            if "pause" not in employees.possible_steps(member):
                continue  # the contact of the owner is not an employee that works
            employees.take_step(member.company_id, member.id, "pause", actor=Actor.system())
            stopped.append(member.id)
        user.active = False
        # Everybody who was logged in with this login is logged out
        security.datastore.set_uniquifier(user, uniquifier=uuid.uuid4().hex)
        admin_log.write(
            admin_id,
            BLOCKED,
            target="user",
            target_id=user_id,
            details={"paused": [str(each) for each in stopped]},
        )


def unblock(user_id: int, *, admin_id: int) -> None:
    with transaction():
        user = _owner(user_id)
        if user.active:
            return
        entry = db.session.scalars(
            select(AdminLog)
            .where(AdminLog.action == BLOCKED, AdminLog.target_id == str(user_id))
            .order_by(AdminLog.created_at.desc())
            .limit(1)
        ).first()
        resumed = 0
        for member_id in entry.details.get("paused", []) if entry else []:
            member = db.session.get(Member, uuid.UUID(member_id))
            # Only the ones this block paused, and only while they are still paused
            if member is not None and member.status == "paused":
                employees.take_step(member.company_id, member.id, "go_on", actor=Actor.system())
                resumed += 1
        user.active = True
        admin_log.write(
            admin_id,
            "login.unblocked",
            target="user",
            target_id=user_id,
            details={"resumed": resumed},
        )
