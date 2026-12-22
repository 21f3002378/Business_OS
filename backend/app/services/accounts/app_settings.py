"""Settings for the whole app, changed by an admin without a new start (sprint 13).

Each key is known: it has a type and limits. Only known keys can be saved. Never a key of an
AI service: those stand only in the server's settings.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from sqlalchemy import select

from app.core.errors import ValidationFailedError
from app.extensions import db
from app.models.admin import AppSetting


@dataclass(frozen=True)
class Setting:
    key: str
    label: str
    kind: type
    default: Any
    least: int = 0
    most: int = 0


KNOWN = {
    each.key: each
    for each in (
        Setting("credits_on", "Credits are switched on", bool, False),
        Setting("registration_open", "Anyone may make their own login", bool, False),
        Setting("start_credits", "Free credits for a new owner", int, 100, 0, 100000),
        Setting("owner_calls_a_day", "AI calls a day for each owner", int, 300, 1, 100000),
        Setting("notice", "A notice for everybody (empty for none)", str, "", 0, 300),
        Setting("posts_off", "Posts that no company can add now", str, "", 0, 2000),
    )
}


def get(key: str) -> Any:
    setting = KNOWN[key]
    row = db.session.scalar(select(AppSetting).where(AppSetting.key == key))
    return setting.default if row is None else row.value


def check(key: str, value: Any) -> Any:
    setting = KNOWN.get(key)
    if setting is None:
        raise ValidationFailedError("That setting does not exist.")
    if setting.kind is bool:
        if not isinstance(value, bool):
            raise ValidationFailedError("Say yes or no.")
    elif setting.kind is int:
        if isinstance(value, bool) or not isinstance(value, int):
            raise ValidationFailedError("A whole number is needed.")
        if not setting.least <= value <= setting.most:
            raise ValidationFailedError(f"Between {setting.least} and {setting.most}.")
    else:
        if not isinstance(value, str) or len(value) > setting.most:
            raise ValidationFailedError(f"At most {setting.most} letters.")
        value = value.replace("\x00", "").strip()
    return value


def put(key: str, value: Any, *, by_id: int) -> Any:
    """Saves the value. The caller writes the admin log in the same transaction."""
    value = check(key, value)
    row = db.session.scalar(select(AppSetting).where(AppSetting.key == key))
    if row is None:
        db.session.add(AppSetting(key=key, value=value, updated_by_id=by_id))
    else:
        row.value = value
        row.updated_by_id = by_id
    return value


def everything() -> list[dict[str, Any]]:
    return [
        {"key": s.key, "label": s.label, "value": get(s.key), "default": s.default}
        for s in KNOWN.values()
    ]
