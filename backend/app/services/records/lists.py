"""Lists and their rows (sprint 27). Every value is checked against the definition by code."""

from __future__ import annotations

import uuid
from datetime import date, timedelta
from math import isfinite
from typing import Any

from app.core.errors import ForbiddenError, NotFoundError, ValidationFailedError
from app.core.history import Actor, audit, emit_event
from app.core.live import announce
from app.core.scope import scoped
from app.core.transaction import transaction
from app.extensions import db
from app.models.contact import Contact
from app.models.lists import CustomList, CustomRow
from app.models.org import Member
from app.services.company.companies import get_company, origin_for, today_in

MOST_ROWS = 5000
LONGEST = {"text": 200, "long_text": 2000, "phone": 30}
MOST_NUMBER = 10**12


class Viewer:
    """Who is looking: the owner, or a person with the posts they hold in the company."""

    def __init__(self, company_id: uuid.UUID, user_id: int, *, owner: bool) -> None:
        self.owner = owner
        self.posts: set[str] = set()
        if not owner:
            self.posts = {
                key
                for key in db.session.scalars(
                    scoped(Member, company_id)
                    .where(Member.user_id == user_id, Member.status != "retired")
                    .with_only_columns(Member.role_key)
                )
                if key
            }

    def may_see(self, found: CustomList) -> bool:
        return self.owner or bool(self.posts & set(found.definition["see"]))

    def may_change(self, found: CustomList) -> bool:
        return self.owner or bool(self.posts & set(found.definition["change"]))


def all_lists(company_id: uuid.UUID, viewer: Viewer) -> list[CustomList]:
    query = scoped(CustomList, company_id).where(CustomList.archived_at.is_(None))
    found = db.session.scalars(query.order_by(CustomList.seq))
    return [each for each in found if viewer.may_see(each)]


def get_list(company_id: uuid.UUID, list_id: uuid.UUID, viewer: Viewer) -> CustomList:
    found = db.session.scalar(
        scoped(CustomList, company_id).where(
            CustomList.id == list_id, CustomList.archived_at.is_(None)
        )
    )
    if found is None or not viewer.may_see(found):
        raise NotFoundError("We could not find that list.", code="list_not_found")
    return found


def fields_for(found: CustomList, viewer: Viewer) -> list[dict[str, Any]]:
    """The fields in use. Amounts are for the owner only (D109)."""
    return [
        field
        for field in found.definition["fields"]
        if not field.get("archived") and (viewer.owner or field["kind"] != "money")
    ]


def rows_of(found: CustomList, viewer: Viewer) -> list[dict[str, Any]]:
    keys = {field["key"] for field in fields_for(found, viewer)}
    rows = db.session.scalars(
        scoped(CustomRow, found.company_id)
        .where(CustomRow.list_id == found.id, CustomRow.archived_at.is_(None))
        .order_by(CustomRow.seq)
        .limit(MOST_ROWS)
    )
    return [
        {"id": row.id, "data": {k: v for k, v in row.data.items() if k in keys}} for row in rows
    ]


def save(
    company_id: uuid.UUID,
    definition: dict[str, Any],
    *,
    actor: Actor,
    list_id: uuid.UUID | None = None,
) -> CustomList:
    """Make an approved list, or the next version of one. A field that is no longer named is
    archived and keeps its values; nothing is deleted."""
    with transaction():
        company = get_company(company_id)
        if list_id is None:
            found = CustomList(
                id=uuid.uuid4(),
                company_id=company_id,
                name=definition["name"],
                version=1,
                data_origin=origin_for(company, actor),
            )
            before: list[dict[str, Any]] = []
            db.session.add(found)
            action = "list.created"
        else:
            found = db.session.scalar(
                scoped(CustomList, company_id)
                .where(CustomList.id == list_id, CustomList.archived_at.is_(None))
                .with_for_update()
            )
            if found is None:
                raise NotFoundError("We could not find that list.", code="list_not_found")
            before = found.definition["fields"]
            found.name = definition["name"]
            found.version += 1
            action = "list.changed"
        fields: list[dict[str, Any]] = []
        used = {field["key"] for field in before}
        number = len(before)
        for wanted in definition["fields"]:
            same = next(
                (
                    old
                    for old in before
                    if old["label"].casefold() == wanted["label"].casefold()
                    and old["kind"] == wanted["kind"]
                ),
                None,
            )
            if same:
                key = same["key"]
            else:
                number += 1
                while f"f{number}" in used:
                    number += 1
                key = f"f{number}"
                used.add(key)
            fields.append({**wanted, "key": key})
        kept = {field["key"] for field in fields}
        fields += [{**old, "archived": True} for old in before if old["key"] not in kept]
        found.definition = {**definition, "fields": fields}
        db.session.flush()
        details = {"list_id": found.id, "name": found.name, "version": found.version}
        audit(
            company_id, action, actor=actor, target_type="list", target_id=found.id, details=details
        )
        emit_event(company_id, action, details)
    announce(company_id, action)
    return found


def archive_list(company_id: uuid.UUID, list_id: uuid.UUID, *, actor: Actor) -> None:
    with transaction():
        found = db.session.scalar(
            scoped(CustomList, company_id)
            .where(CustomList.id == list_id, CustomList.archived_at.is_(None))
            .with_for_update()
        )
        if found is None:
            raise NotFoundError("We could not find that list.", code="list_not_found")
        found.archived_at = db.func.now()
        details = {"list_id": found.id, "name": found.name}
        audit(
            company_id,
            "list.archived",
            actor=actor,
            target_type="list",
            target_id=found.id,
            details=details,
        )
        emit_event(company_id, "list.archived", details)
    announce(company_id, "list.archived")


def _value(company_id: uuid.UUID, field: dict[str, Any], value: Any) -> Any:
    kind = field["kind"]
    label = field["label"]

    def wrong(words: str) -> ValidationFailedError:
        message = f"{label}: {words}"
        return ValidationFailedError(message, fields=[{"field": field["key"], "message": message}])

    if kind in LONGEST:
        if not isinstance(value, str) or len(value) > LONGEST[kind]:
            raise wrong(f"write at most {LONGEST[kind]} letters.")
        return value.strip() or None
    if kind == "number":
        if (
            isinstance(value, bool)
            or not isinstance(value, int | float)
            or not isfinite(value)
            or abs(value) > MOST_NUMBER
        ):
            raise wrong("write a number.")
        return value
    if kind == "money":
        if type(value) is not int or not 0 <= value <= MOST_NUMBER:
            raise wrong("write an amount.")
        return value
    if kind == "date":
        try:
            return date.fromisoformat(value).isoformat()
        except (TypeError, ValueError):
            raise wrong("choose a date.") from None
    if kind == "yes_no":
        if not isinstance(value, bool):
            raise wrong("choose yes or no.")
        return value
    if kind == "choice":
        if value not in field["options"]:
            raise wrong("choose one of the answers.")
        return value
    model = Contact if kind == "link_contact" else Member
    try:
        wanted = uuid.UUID(str(value))
    except ValueError:
        raise wrong("choose one from your records.") from None
    if db.session.scalar(scoped(model, company_id).where(model.id == wanted)) is None:
        raise wrong("choose one from your records.")
    return str(wanted)


def _clean(found: CustomList, viewer: Viewer, data: dict[str, Any]) -> dict[str, Any]:
    fields = {field["key"]: field for field in fields_for(found, viewer)}
    cleaned: dict[str, Any] = {}
    for key, value in data.items():
        if key not in fields:
            raise ValidationFailedError("This list does not have that field.")
        cleaned[key] = None if value in (None, "") else _value(found.company_id, fields[key], value)
    return cleaned


def save_row(
    company_id: uuid.UUID,
    list_id: uuid.UUID,
    data: dict[str, Any],
    viewer: Viewer,
    *,
    actor: Actor,
    row_id: uuid.UUID | None = None,
) -> uuid.UUID:
    """A new row, or new values for the named fields of an old one."""
    with transaction():
        found = get_list(company_id, list_id, viewer)
        if not viewer.may_change(found):
            raise ForbiddenError("You can read this list and not change it.")
        cleaned = _clean(found, viewer, data)
        if row_id is None:
            values = {key: value for key, value in cleaned.items() if value is not None}
            if not values:
                raise ValidationFailedError("Write something in at least one field.")
            row = CustomRow(
                id=uuid.uuid4(),
                company_id=company_id,
                list_id=found.id,
                data=values,
                data_origin=origin_for(get_company(company_id), actor),
            )
            db.session.add(row)
            action = "list.row_added"
        else:
            row = _row(found, row_id)
            merged = {**row.data, **cleaned}
            row.data = {key: value for key, value in merged.items() if value is not None}
            action = "list.row_changed"
        db.session.flush()
        _note(found, row.id, action, actor)
    announce(company_id, action)
    return row.id


def archive_row(
    company_id: uuid.UUID, list_id: uuid.UUID, row_id: uuid.UUID, viewer: Viewer, *, actor: Actor
) -> None:
    with transaction():
        found = get_list(company_id, list_id, viewer)
        if not viewer.may_change(found):
            raise ForbiddenError("You can read this list and not change it.")
        row = _row(found, row_id)
        row.archived_at = db.func.now()
        _note(found, row.id, "list.row_archived", actor)
    announce(company_id, "list.row_archived")


def _row(found: CustomList, row_id: uuid.UUID) -> CustomRow:
    row = db.session.scalar(
        scoped(CustomRow, found.company_id)
        .where(
            CustomRow.id == row_id, CustomRow.list_id == found.id, CustomRow.archived_at.is_(None)
        )
        .with_for_update()
    )
    if row is None:
        raise NotFoundError("We could not find that line.", code="row_not_found")
    return row


def _note(found: CustomList, row_id: uuid.UUID, action: str, actor: Actor) -> None:
    # The values stay out of the history: the row itself has them
    details = {"list_id": found.id, "row_id": row_id, "name": found.name}
    audit(
        found.company_id,
        action,
        actor=actor,
        target_type="list",
        target_id=found.id,
        details=details,
    )
    emit_event(found.company_id, action, details)


def due(company_id: uuid.UUID, viewer: Viewer) -> list[dict[str, Any]]:
    """Reminders for today: the day has come to be told, and the date is not over. Worked out
    when somebody looks, so a day without the app loses nothing."""
    today = today_in(get_company(company_id))
    found: list[dict[str, Any]] = []
    for each in all_lists(company_id, viewer):
        reminder = each.definition.get("reminder")
        if not reminder:
            continue
        fields = fields_for(each, viewer)
        of = next((f for f in fields if f["label"] == reminder["field"]), None)
        if of is None:
            continue
        title = next((f for f in fields if f["label"] == each.definition["title_field"]), None)
        last = today + timedelta(days=reminder["days_before"])
        value = CustomRow.data[of["key"]].astext
        rows = db.session.scalars(
            scoped(CustomRow, company_id)
            .where(
                CustomRow.list_id == each.id,
                CustomRow.archived_at.is_(None),
                value >= today.isoformat(),
                value <= last.isoformat(),
            )
            .order_by(value)
            .limit(20)
        )
        for row in rows:
            named = row.data.get(title["key"]) if title and title["kind"] in LONGEST else None
            found.append(
                {
                    "list_id": each.id,
                    "list": each.name,
                    "row_id": row.id,
                    "what": named or each.name,
                    "label": of["label"],
                    "day": row.data[of["key"]],
                }
            )
    return found
