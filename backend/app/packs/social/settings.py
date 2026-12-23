"""The owner's settings of the Posts page (S46-04, D293): where the business posts and how often,
the goal of the month, the hashtags, one contact line.

They live in the ``attributes`` of the company's ``social`` pack row (no table of their own) and
change only by the owner's **Save**, audited. Every value is checked by code: a platform of
``platforms.json``, posts a month within the bounds, a goal of the list, hashtags of a ``#`` and
2 to 30 letters or digits (Hindi too), a contact line with no number but a phone number and no
price or promise.
"""

from __future__ import annotations

import re
import unicodedata
import uuid
from typing import Any

from app.core.errors import AppError, ValidationFailedError
from app.core.history import Actor, audit, emit_event
from app.core.scope import scoped
from app.core.transaction import transaction
from app.engine.abilities.checks import promises
from app.extensions import db
from app.models.company import CompanyPack
from app.packs.social.platforms import plan_rules, platforms, word

KEY = "social"
SAVED = "social.settings_saved"
_NUMBER = re.compile(r"\+?\d[\d\s-]*\d|\d")
# A number in the contact line may only be a phone number: this many digits or more
PHONE_DIGITS = 8


def _row(company_id: uuid.UUID, *, lock: bool = False) -> CompanyPack:
    query = scoped(CompanyPack, company_id).where(CompanyPack.pack_key == KEY)
    if lock:
        query = query.with_for_update()
    row = db.session.scalar(query)
    if row is None or not row.enabled:
        raise AppError("This company does not use this feature.", code="pack_not_used", status=404)
    return row


def get_settings(company_id: uuid.UUID) -> dict[str, Any] | None:
    """The saved settings, or None while the owner never saved any."""
    found = (_row(company_id).attributes or {}).get("settings")
    return dict(found) if isinstance(found, dict) else None


def needed(company_id: uuid.UUID) -> dict[str, Any]:
    """The settings, or 409 "Choose where you post first." while there are none."""
    found = get_settings(company_id)
    if not found or not found.get("platforms"):
        raise AppError(word("errors.no_settings"), code="no_settings", status=409)
    return found


def is_tag(text: str) -> bool:
    """A ``#`` and 2 to 30 letters or digits; the marks of Hindi letters count with them."""
    if not text.startswith("#"):
        return False
    body = text[1:]
    if not 2 <= len(body) <= 30 or not body[:1].isalnum():
        return False
    return all(ch.isalnum() or unicodedata.category(ch) in ("Mn", "Mc") for ch in body)


def check_contact_line(text: str) -> list[str]:
    """What is wrong with the contact line, in the owner's words."""
    rules = plan_rules()
    problems = []
    if len(text) > rules.most_contact_chars:
        problems.append(word("errors.long_contact", most=rules.most_contact_chars))
    for found in _NUMBER.findall(text):
        if len(re.sub(r"\D", "", found)) < PHONE_DIGITS:
            problems.append(word("errors.contact_number"))
            break
    if said := promises(text):
        problems.append(word("errors.contact_promise", words=", ".join(said)))
    return problems


def check_settings(values: dict[str, Any]) -> dict[str, Any]:
    """The settings as they are kept, or 422 with every problem in the owner's words."""
    rules = plan_rules()
    known = platforms()
    problems: list[dict[str, str]] = []

    def wrong(field: str, message: str) -> None:
        problems.append({"field": field, "message": message})

    chosen: dict[str, int] = {}
    for key, count in (values.get("platforms") or {}).items():
        if key not in known:
            wrong("platforms", word("errors.bad_platform", key=key))
            continue
        bounds = rules.per_month
        if not isinstance(count, int) or isinstance(count, bool):
            count = -1
        if not bounds.fewest <= count <= bounds.most:
            wrong("platforms", word("errors.per_month", fewest=bounds.fewest, most=bounds.most))
            continue
        chosen[key] = count
    if not chosen and not problems:
        wrong("platforms", word("errors.no_platform"))
    goal = str(values.get("goal") or "")
    if rules.goal(goal) is None:
        wrong("goal", word("errors.bad_goal"))
    tags: list[str] = []
    for raw in values.get("tags") or []:
        tag = str(raw).strip()
        if not is_tag(tag):
            wrong("tags", word("errors.bad_tag", tag=tag or "#"))
        elif tag.casefold() in {each.casefold() for each in tags}:
            wrong("tags", word("errors.tag_twice", tag=tag))
        else:
            tags.append(tag)
    if len(tags) > rules.most_tags:
        wrong("tags", word("errors.many_tags", most=rules.most_tags))
    contact = " ".join(str(values.get("contact_line") or "").split())
    for message in check_contact_line(contact):
        wrong("contact_line", message)
    item = values.get("goal_item_id")
    if problems:
        raise ValidationFailedError(problems[0]["message"], fields=problems)
    return {
        # In the order of platforms.json, so slots and pages read the same each time
        "platforms": {key: chosen[key] for key in known if key in chosen},
        "goal": goal,
        "goal_item_id": str(item) if item else None,
        "tags": tags,
        "contact_line": contact,
    }


def save_settings(company_id: uuid.UUID, values: dict[str, Any], *, actor: Actor) -> dict[str, Any]:
    """The owner's **Save**: checked, kept and audited in one transaction."""
    kept = check_settings(values)
    with transaction():
        row = _row(company_id, lock=True)
        before = (row.attributes or {}).get("settings")
        row.attributes = {**(row.attributes or {}), "settings": kept}
        details = {"settings": kept, "first": before is None}
        audit(
            company_id,
            SAVED,
            actor=actor,
            target_type="company_pack",
            target_id=row.id,
            details=details,
        )
        emit_event(company_id, SAVED, {"first": before is None})
    return kept


def sample_settings(
    company_id: uuid.UUID, values: dict[str, Any], *, actor: Actor
) -> dict[str, Any]:
    """The settings a sample's data file gives (S46-13): the pack row is switched on first, as
    the Marketing department brings it (D283), then the values are saved as by the owner's
    **Save**. Only in a sample company; nothing is planned or written here."""
    from app.engine.packs import registered_packs
    from app.services.company.companies import get_company

    company = get_company(company_id)
    if not company.is_sample:
        raise AppError(
            "Sample data can only be loaded into a sample company.",
            code="not_a_sample",
            status=409,
        )
    with transaction():
        there = db.session.scalar(
            scoped(CompanyPack, company_id).where(CompanyPack.pack_key == KEY)
        )
        if there is None:
            db.session.add(
                CompanyPack(
                    company_id=company_id,
                    pack_key=KEY,
                    version=registered_packs()[KEY].version,
                    data_origin="generated",
                )
            )
            db.session.flush()
        return save_settings(company_id, values, actor=actor)
