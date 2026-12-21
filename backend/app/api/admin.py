"""The control room: only for an admin who gave the code of the phone (sprint 13).

Everybody else gets 404, also for the pages that ask for the code. Every change of an admin
writes one row of the admin log in the same transaction.
"""

from datetime import date

from flask import Blueprint, request
from flask_security import auth_required, current_user
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from sqlalchemy import select

from app.core.errors import NotFoundError, ValidationFailedError
from app.core.security.admin import admin_only
from app.core.transaction import transaction
from app.engine import model_list, running
from app.extensions import db
from app.models.admin import AdminLog
from app.models.credits import CreditRequest, Wallet
from app.services.accounts import (
    admin_access,
    admin_log,
    app_settings,
    control_room,
    error_log,
    owner_logins,
)
from app.services.company import building_blocks
from app.services.talk import wishes as wishes_service
from app.services.work import credits, job_feedback, owner_limits

bp = Blueprint("admin", __name__)
PREFIX = "/admin"


@bp.before_request
def _hide_options():
    """An OPTIONS request says which methods exist: it gets the same 404."""
    if request.method == "OPTIONS":
        raise NotFoundError()


class CodeIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: str = Field(min_length=6, max_length=12)


class SettingIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    value: bool | int | str


class AddIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    credits: int
    note: str = Field(default="", max_length=300)
    request_id: str = Field(min_length=8, max_length=64)


class LimitIn(BaseModel):
    """What is sent replaces all three: leaving one out takes it away."""

    model_config = ConfigDict(extra="forbid")

    calls_a_day: int | None = None
    bonus: int | None = None
    until: date | None = None


@bp.get(f"{PREFIX}/session")
@admin_only(code_needed=False)
def session_state():
    """Is the code needed now? Only an admin gets any answer."""
    return {"open": admin_access.is_open()}


@bp.post(f"{PREFIX}/verify")
@admin_only(code_needed=False)
def verify():
    body = CodeIn.model_validate(request.get_json(silent=True) or {})
    if not admin_access.check_code(current_user, body.code):
        raise ValidationFailedError("That code does not work. Try the next one.")
    with transaction():
        admin_log.write(current_user.id, "admin.opened")
    return {"open": True}


@bp.post(f"{PREFIX}/close")
@admin_only(code_needed=False)
def close():
    admin_access.close()
    return {"open": False}


@bp.get(f"{PREFIX}/everything")
@admin_only
def everything():
    return {
        "numbers": control_room.everything(),
        "by_day": control_room.by_day(),
        "by_kind_of_work": control_room.by_kind_of_work(),
        "by_model": control_room.by_model(),
        "running": running.look(),
    }


@bp.get(f"{PREFIX}/owners")
@admin_only
def owners():
    return {"owners": control_room.owners()}


@bp.get(f"{PREFIX}/companies")
@admin_only
def companies():
    return {"companies": control_room.companies()}


@bp.get(f"{PREFIX}/use/<uuid:of_company>")
@admin_only
def company_use(of_company):
    return control_room.company_use(of_company)


@bp.get(f"{PREFIX}/wishes")
@admin_only
def wishes():
    """What owners asked for that nobody can do yet (S30-07)."""
    return {"wishes": wishes_service.across_companies()}


@bp.get(f"{PREFIX}/wrong-results")
@admin_only
def wrong_results():
    """What owners marked as wrong, samples and real (S34-04). Names are hidden as stored."""
    role = (request.args.get("role") or "").strip()[:80] or None
    return {
        "rows": job_feedback.wrong_across_companies(role),
        "roles": job_feedback.roles_marked_wrong(),
    }


@bp.get(f"{PREFIX}/models")
@admin_only
def models():
    return model_list.models()


@bp.get(f"{PREFIX}/owners/<int:user_id>")
@admin_only
def owner(user_id):
    found = control_room.owner(user_id)
    if found is None:
        raise NotFoundError()
    return found


@bp.post(f"{PREFIX}/owners/<int:user_id>/credits")
@admin_only
def add_credits(user_id):
    """ "Paid, add credits": one entry; the same request id twice counts once."""
    body = AddIn.model_validate(request.get_json(silent=True) or {})
    if control_room.owner(user_id) is None:
        raise NotFoundError()
    entry = credits.add(
        user_id, body.credits, note=body.note, request_id=body.request_id, by_id=current_user.id
    )
    return {"credits_left": credits.balance(entry.wallet_id)}


class NewOwnerIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: str = Field(min_length=3, max_length=254)


def _link_out(token: str) -> dict:
    hours = int(owner_logins.LIFETIME.total_seconds() // 3600)
    return {"path": f"/join#{token}", "expires_in_hours": hours}


@bp.post(f"{PREFIX}/owners")
@admin_only
def make_owner():
    """A new owner login and a one-time link in which the owner chooses the password (48 hours)."""
    try:
        body = NewOwnerIn.model_validate(request.get_json(silent=True) or {})
    except ValidationError as error:
        raise ValidationFailedError("Write the email address of the owner.") from error
    user, token = owner_logins.make(body.email, admin_id=current_user.id)
    return {"user_id": user.id, "email": user.email, **_link_out(token)}


@bp.post(f"{PREFIX}/owners/<int:user_id>/password-link")
@admin_only
def owner_password_link(user_id):
    """A new password for an owner is a new one-time link. Nobody sees the password."""
    return _link_out(owner_logins.new_password_link(user_id, admin_id=current_user.id))


@bp.post(f"{PREFIX}/owners/<int:user_id>/block")
@admin_only
def block_owner(user_id):
    """The login cannot log in, its sessions end, its AI employees are paused."""
    owner_logins.block(user_id, admin_id=current_user.id)
    return control_room.owner(user_id)


@bp.post(f"{PREFIX}/owners/<int:user_id>/unblock")
@admin_only
def unblock_owner(user_id):
    owner_logins.unblock(user_id, admin_id=current_user.id)
    return control_room.owner(user_id)


@bp.put(f"{PREFIX}/owners/<int:user_id>/limit")
@admin_only
def put_limit(user_id):
    """The AI calls a day for one owner, and "more for a while" with an end date (D110)."""
    body = LimitIn.model_validate(request.get_json(silent=True) or {})
    if control_room.owner(user_id) is None:
        raise NotFoundError()
    owner_limits.check(body.calls_a_day, body.bonus, body.until)
    with transaction():
        wallet = credits.wallet_of(user_id)
        before = {
            "calls_a_day": wallet.calls_a_day,
            "bonus": wallet.calls_bonus,
            "until": wallet.calls_bonus_until,
        }
        wallet.calls_a_day = body.calls_a_day
        wallet.calls_bonus = body.bonus
        wallet.calls_bonus_until = body.until
        admin_log.write(
            current_user.id,
            "owner.limit_changed",
            target="owner",
            target_id=user_id,
            details={"from": before, "to": body.model_dump()},
        )
    return control_room.owner(user_id)


@bp.get(f"{PREFIX}/requests")
@admin_only
def requests():
    rows = db.session.execute(
        select(Wallet.user_id, CreditRequest.note, CreditRequest.created_at)
        .join(Wallet, Wallet.id == CreditRequest.wallet_id)
        .where(CreditRequest.answered_at.is_(None))
        .order_by(CreditRequest.created_at)
    ).all()
    return {
        "requests": [
            {"user_id": user_id, "note": note, "at": at.isoformat()} for user_id, note, at in rows
        ]
    }


@bp.get(f"{PREFIX}/settings")
@admin_only
def settings():
    blocks = building_blocks.building_blocks()
    posts = [
        {"key": each.key, "title": each.title}
        for each in blocks.members
        if each.key != blocks.head.key
    ]
    return {"settings": app_settings.everything(), "prices": credits.prices(), "posts": posts}


@bp.put(f"{PREFIX}/settings/<key>")
@admin_only
def put_setting(key):
    body = SettingIn.model_validate(request.get_json(silent=True) or {})
    with transaction():
        old = app_settings.get(key) if key in app_settings.KNOWN else None
        value = app_settings.put(key, body.value, by_id=current_user.id)
        admin_log.write(
            current_user.id,
            "setting.changed",
            target="setting",
            target_id=key,
            details={"from": old, "to": value},
        )
    return {"key": key, "value": value}


@bp.get(f"{PREFIX}/log")
@admin_only
def log():
    rows = db.session.scalars(select(AdminLog).order_by(AdminLog.seq.desc()).limit(200))
    return {
        "log": [
            {
                "at": row.created_at.isoformat(),
                "user_id": row.user_id,
                "action": row.action,
                "target": row.target,
                "target_id": row.target_id,
                "details": row.details,
            }
            for row in rows
        ]
    }


@bp.get(f"{PREFIX}/errors")
@admin_only
def errors():
    """What went wrong, and what owners reported. No text of any business is in it."""
    return {"errors": error_log.latest()}


# ``auth_required`` is not used on purpose: a wrong or missing login must look like a missing page
_ = auth_required
