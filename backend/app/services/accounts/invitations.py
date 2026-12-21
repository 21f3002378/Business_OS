"""Links that let a person join, or choose a new password (sprint 12).

The link carries a long random token (``/join#<token>``; the part after "#" never goes to a
server log). Only its SHA-256 is saved. A link works once, for seven days, and the owner can
cancel it. Every wrong link gives the same answer: nobody learns why it failed.
"""

from __future__ import annotations

import hashlib
import secrets
import uuid
from dataclasses import dataclass
from datetime import timedelta

from flask import current_app
from flask_security import hash_password
from sqlalchemy import select, update

from app.core.errors import AppError, ForbiddenError
from app.core.history import Actor, audit, emit_event
from app.core.security import passwords
from app.core.transaction import transaction
from app.extensions import db
from app.models.auth import User
from app.models.company import Company, Membership
from app.models.invitation import Invitation
from app.models.org import Member
from app.services.accounts.users import create_user, get_user_by_email
from app.services.company.companies import origin_for
from app.services.company.people import get_person
from app.services.work.tasks import now_utc

LIFETIME = timedelta(days=7)
BAD_LINK = "This link does not work any more. Ask for a new one."


@dataclass(frozen=True)
class LinkLook:
    kind: str
    company_name: str | None
    person_name: str | None
    # Known only for a password link, so the page can say whose password it is
    email: str | None


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def make_link(
    *,
    kind: str,
    company_id: uuid.UUID | None,
    member: Member | None,
    user_id: int | None,
    created_by: int,
    lifetime: timedelta = LIFETIME,
) -> tuple[Invitation, str]:
    token = secrets.token_urlsafe(32)
    row = Invitation(
        id=uuid.uuid4(),
        kind=kind,
        company_id=company_id,
        member_id=member.id if member else None,
        user_id=user_id,
        token_hash=_hash(token),
        expires_at=now_utc() + lifetime,
        created_by_id=created_by,
    )
    db.session.add(row)
    return row, token


def _cancel_open(*, member_id: uuid.UUID, kind: str) -> None:
    db.session.execute(
        update(Invitation)
        .where(
            Invitation.member_id == member_id,
            Invitation.kind == kind,
            Invitation.used_at.is_(None),
            Invitation.revoked_at.is_(None),
        )
        .values(revoked_at=now_utc())
    )


def invite_person(company_id: uuid.UUID, member_id: uuid.UUID, *, actor: Actor) -> str:
    """A new link for a person who has no login yet. An older open link stops working."""
    with transaction():
        member = get_person(company_id, member_id, lock=True)
        if member.user_id is not None or member.status == "retired":
            raise AppError(
                "This person has a login already, or has left.",
                code="cannot_invite",
                status=409,
            )
        _cancel_open(member_id=member.id, kind="staff")
        row, token = make_link(
            kind="staff",
            company_id=company_id,
            member=member,
            user_id=None,
            created_by=int(actor.id),
        )
        audit(
            company_id,
            "person.invited",
            actor=actor,
            target_type="member",
            target_id=member.id,
            details={"name": member.display_name, "invitation_id": row.id},
        )
    return token


def password_link(company_id: uuid.UUID, member_id: uuid.UUID, *, actor: Actor) -> str:
    """A link for a person with a login, to choose a new password."""
    with transaction():
        member = get_person(company_id, member_id, lock=True)
        if member.user_id is None:
            raise AppError("This person has no login.", code="no_login", status=409)
        if not _only_here(company_id, member.user_id):
            raise AppError(
                "This login also opens other companies. The person must change the password "
                "themselves.",
                code="login_is_shared",
                status=409,
            )
        _cancel_open(member_id=member.id, kind="password")
        row, token = make_link(
            kind="password",
            company_id=company_id,
            member=member,
            user_id=member.user_id,
            created_by=int(actor.id),
        )
        audit(
            company_id,
            "person.password_link",
            actor=actor,
            target_type="member",
            target_id=member.id,
            details={"name": member.display_name, "invitation_id": row.id},
        )
    return token


def _only_here(company_id: uuid.UUID, user_id: int) -> bool:
    """The login opens no other company: only then may an owner change its password."""
    other = db.session.scalar(
        select(Membership.id).where(
            Membership.user_id == user_id, Membership.company_id != company_id
        )
    )
    return other is None


def open_links(company_id: uuid.UUID) -> dict[uuid.UUID, str]:
    """Who has a link that still works, by member: the kind of the link."""
    rows = db.session.execute(
        select(Invitation.member_id, Invitation.kind).where(
            Invitation.company_id == company_id,
            Invitation.used_at.is_(None),
            Invitation.revoked_at.is_(None),
            Invitation.expires_at > now_utc(),
        )
    ).all()
    return {row.member_id: row.kind for row in rows if row.member_id}


def cancel_link(company_id: uuid.UUID, member_id: uuid.UUID, *, actor: Actor) -> None:
    with transaction():
        member = get_person(company_id, member_id)
        db.session.execute(
            update(Invitation)
            .where(
                Invitation.member_id == member.id,
                Invitation.used_at.is_(None),
                Invitation.revoked_at.is_(None),
            )
            .values(revoked_at=now_utc())
        )
        audit(
            company_id,
            "person.link_cancelled",
            actor=actor,
            target_type="member",
            target_id=member.id,
            details={"name": member.display_name},
        )


def _find(token: str) -> Invitation | None:
    row = db.session.scalars(
        select(Invitation).where(Invitation.token_hash == _hash(token))
    ).one_or_none()
    if row is None or row.used_at or row.revoked_at or row.expires_at <= now_utc():
        return None
    member = db.session.get(Member, row.member_id) if row.member_id else None
    if row.kind != "owner" and row.company_id is not None:
        company = db.session.get(Company, row.company_id)
        if member is None or member.status == "retired" or company is None or company.archived_at:
            return None
    if row.kind == "password" and (
        row.user_id is None
        or not member
        or member.user_id != row.user_id
        or not _only_here(row.company_id, row.user_id)
    ):
        return None
    if row.kind == "staff" and member and member.user_id is not None:
        return None
    if row.kind == "owner":
        user = db.session.get(User, row.user_id) if row.user_id else None
        if user is None or not user.active:
            return None
    return row


def look(token: str) -> LinkLook:
    row = _find(token)
    if row is None:
        raise ForbiddenError(BAD_LINK)
    company = db.session.get(Company, row.company_id) if row.company_id else None
    member = db.session.get(Member, row.member_id) if row.member_id else None
    user = (
        db.session.get(User, row.user_id)
        if row.kind in ("password", "owner") and row.user_id
        else None
    )
    return LinkLook(
        kind=row.kind,
        company_name=company.name if company else None,
        person_name=member.display_name if member else None,
        email=user.email if user else None,
    )


def accept(token: str, *, email: str | None, password: str, logged_in: User | None = None) -> None:
    """Use the link once. A staff link makes the login, or (for somebody who is logged in)
    adds the company to the login they have; a password link sets the new password."""
    row = _find(token)
    if row is None:
        raise ForbiddenError(BAD_LINK)
    claimed = _claim(row.id)
    if not claimed:
        raise ForbiddenError(BAD_LINK)
    try:
        if row.kind in ("password", "owner"):
            _set_password(row, password)
        elif row.kind == "staff" and logged_in is not None and logged_in.is_authenticated:
            _join(row, logged_in)
        elif row.kind == "staff":
            if (email or "").strip() and get_user_by_email(email or "") is not None:
                raise AppError(
                    "That email already has a login. Log in with it, then open this link again.",
                    code="email_in_use",
                    status=409,
                )
            _join(row, create_user(email or "", password))
        else:
            raise ForbiddenError(BAD_LINK)
    except Exception:
        db.session.rollback()
        # The person may try again with a better password
        db.session.execute(update(Invitation).where(Invitation.id == row.id).values(used_at=None))
        db.session.commit()
        raise


def _claim(invitation_id: uuid.UUID) -> bool:
    """Only one request can use a link: the first one wins."""
    claimed = db.session.scalar(
        update(Invitation)
        .where(
            Invitation.id == invitation_id,
            Invitation.used_at.is_(None),
            Invitation.revoked_at.is_(None),
            Invitation.expires_at > now_utc(),
        )
        .values(used_at=now_utc())
        .returning(Invitation.id)
    )
    db.session.commit()
    return claimed is not None


def _join(row: Invitation, user: User) -> None:
    """Put the person on this login. A login that exists is used only when the person is logged
    in with it: a link never checks a password, or it would let anybody guess passwords."""
    with transaction():
        member = db.session.scalars(
            select(Member).where(Member.id == row.member_id).with_for_update()
        ).one()
        if member.user_id is not None:
            raise AppError("This person has a login already.", code="already_in", status=409)
        company = db.session.get_one(Company, row.company_id)
        if db.session.scalar(
            select(Membership.id).where(
                Membership.company_id == company.id, Membership.user_id == user.id
            )
        ):
            raise AppError("This login is already in the company.", code="already_in", status=409)
        db.session.add(
            Membership(
                company_id=company.id,
                user_id=user.id,
                role="staff",
                data_origin=origin_for(company, Actor.system()),
            )
        )
        member.user_id = user.id
        member.status = "active"
        audit(
            company.id,
            "person.joined",
            actor=Actor(kind="user", id=str(user.id)),
            target_type="member",
            target_id=member.id,
            details={"name": member.display_name},
        )
        emit_event(company.id, "person.joined", {"member_id": member.id})


def _set_password(row: Invitation, password: str) -> None:
    security = current_app.extensions["security"]
    problems, normalized = security._password_util.validate(password, is_register=True)
    if problems:
        from app.core.errors import ValidationFailedError

        message = " ".join(str(problem) for problem in problems)
        raise ValidationFailedError(message, fields=[{"field": "password", "message": message}])
    user = db.session.get_one(User, row.user_id)
    passwords.check(normalized, user.email)
    with transaction():
        user = db.session.get_one(User, row.user_id)
        user.password = hash_password(normalized)
        # Everybody who was logged in with the old password is logged out
        security.datastore.set_uniquifier(user, uniquifier=uuid.uuid4().hex)
