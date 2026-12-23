"""What Zoya may use, and the slots of the month, both made by code (S46-04, D284, D288).

The material comes from readers that other packs register (``readers.py``): finished work, short
clips, products with photos. Code leaves out everything the owner did not allow (**May be posted**
for a client's work, a photo and stock for a product) before the model sees anything, ranks the
rest by a fixed order (not posted yet first, then the newest, then the best sold) and writes each
line in its own words. A line never names a client, a contact or an amount.

The slots are code's too: for each platform the owner ticked, its posts a month spread over the
month on the platform's usual days, never before the day after tomorrow. Days are never the
model's.
"""

from __future__ import annotations

import calendar
import uuid
from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Any

from sqlalchemy import select

from app.core.errors import NotFoundError, ValidationFailedError
from app.core.history import Actor, audit, emit_event
from app.core.transaction import transaction
from app.engine.packs import enabled_packs
from app.extensions import db
from app.packs.social import settings as social_settings
from app.packs.social.models import SocialPost
from app.packs.social.platforms import DAYS, plan_rules, platforms, said, word, words
from app.packs.social.readers import ABOUT, MAY_POST, Material, readers
from app.services.work.tasks import now_utc

MAY_POST_SET = "social.may_post_set"
ABOUT_SET = "social.about_set"
MATERIAL_JOB = "social.material"


# --- The material --------------------------------------------------------------------------


def _days() -> dict[str, int]:
    rules = plan_rules()
    return {"finished": rules.finished_within_days, "sold": rules.sold_within_days}


def all_material(company_id: uuid.UUID, today: date) -> list[Material]:
    """Everything the packs of the company know, allowed or not, for the owner's page."""
    packs = set(enabled_packs(company_id))
    found: list[Material] = []
    for reader in readers(packs):
        found += reader(company_id, today, _days())
    return found


def posted_on(company_id: uuid.UUID) -> dict[str, list[str]]:
    """The platforms each material was posted on before (the owner's I posted it)."""
    found: dict[str, list[str]] = {}
    for material, platform in db.session.execute(
        select(SocialPost.material, SocialPost.platform)
        .where(SocialPost.company_id == company_id, SocialPost.state == "posted")
        .order_by(SocialPost.posted_at)
    ):
        source = (material or {}).get("source") or {}
        key = f"{source.get('type')}:{source.get('id')}"
        if platform not in found.setdefault(key, []):
            found[key].append(platform)
    return found


def _rank(each: Material, posted: dict[str, list[str]]) -> tuple:
    newest = -(each.finished_on.toordinal() if each.finished_on else 0)
    return (bool(posted.get(each.key)), newest, -(each.sold or 0), each.key)


def allowed(company_id: uuid.UUID, today: date) -> list[Material]:
    """What Zoya may use, best first, at most ``most_material``."""
    posted = posted_on(company_id)
    found = [each for each in all_material(company_id, today) if each.may_post]
    found.sort(key=lambda each: _rank(each, posted))
    return found[: plan_rules().most_material]


def _length(each: Material, language: str) -> str | None:
    if not each.seconds:
        return None
    if each.seconds >= 60:
        return said(words()["material"]["minutes"], language, count=round(each.seconds / 60))
    return said(words()["material"]["seconds"], language, count=round(each.seconds))


def title_of(each: Material, language: str = "en") -> str:
    if each.title:
        return each.title
    finished = said(words()["material"]["finished"], language)
    return f"{each.label} ({finished})" if each.label else finished


def line_of(
    each: Material, today: date, posted: list[str], language: str = "en", *, sold_days: int = 30
) -> str:
    """Code's line for one material, as the model and the owner read it."""
    wording = words()["material"]
    names = {key: doc.name for key, doc in platforms().items()}
    parts = [said(words()["kinds"][each.kind], language), f"'{title_of(each, language)}'"]
    if each.type == "item":
        if each.sold is not None:
            parts.append(said(wording["sold"], language, count=each.sold))
        parts.append(said(wording["in_stock"], language))
        if each.about:
            parts.append(each.about)
    else:
        if length := _length(each, language):
            parts.append(length)
        if each.shape and each.shape in wording["shapes"]:
            parts.append(said(wording["shapes"][each.shape], language))
        if not each.file_ids and each.link:
            parts.append(said(wording["as_link"], language))
        if each.finished_on:
            days = (today - each.finished_on).days
            parts.append(
                said(wording["finished_ago"], language, days=days)
                if days > 0
                else said(wording["finished_today"], language)
            )
        if each.about:
            parts.append(said(wording["hook"], language, hook=each.about))
        if each.can_give_clips:
            parts.append(said(wording["gives_clips"], language))
    if posted:
        shown = ", ".join(said(names[key].model_dump(), language) for key in posted if key in names)
        parts.append(said(wording["posted_on"], language, platforms=shown))
    else:
        parts.append(said(wording["not_posted"], language))
    return ", ".join(parts)


# --- The owner's switches ------------------------------------------------------------------


def set_may_post(
    company_id: uuid.UUID, enquiry_id: uuid.UUID, value: bool, *, actor: Actor
) -> dict[str, Any]:
    """**May be posted** of one finished order: the owner's word that the client agreed (or that
    it is the company's own work). Audited; off again at any time."""
    if "client_work" not in enabled_packs(company_id):
        raise NotFoundError(word("errors.no_order"), code="order_not_found")
    from app.packs.client_work.posts_material import order_exists

    with transaction():
        row = order_exists(company_id, enquiry_id)
        if row is None:
            raise NotFoundError(word("errors.no_order"), code="order_not_found")
        said_by = {"value": bool(value), "by": actor.id, "on": now_utc().isoformat()}
        row.attributes = {**(row.attributes or {}), MAY_POST: said_by}
        details = {"enquiry_id": str(enquiry_id), "value": bool(value)}
        audit(
            company_id,
            MAY_POST_SET,
            actor=actor,
            target_type="enquiry",
            target_id=enquiry_id,
            details=details,
        )
        emit_event(company_id, MAY_POST_SET, details)
    return details


def set_about(
    company_id: uuid.UUID, item_id: uuid.UUID, text: str, *, actor: Actor
) -> dict[str, Any]:
    """ "About this product": one short line in the item's attributes, audited."""
    if "inventory" not in enabled_packs(company_id):
        raise NotFoundError(word("errors.no_product"), code="product_not_found")
    from app.packs.inventory.posts_material import product_of

    text = " ".join(str(text or "").split())
    most = plan_rules().most_about_chars
    if len(text) > most:
        raise ValidationFailedError(
            word("errors.long_about", most=most),
            fields=[{"field": "text", "message": word("errors.long_about", most=most)}],
        )
    with transaction():
        item = product_of(company_id, item_id)
        if item is None:
            raise NotFoundError(word("errors.no_product"), code="product_not_found")
        item.attributes = {**(item.attributes or {}), ABOUT: text}
        details = {"item_id": str(item_id), "chars": len(text)}
        audit(
            company_id,
            ABOUT_SET,
            actor=actor,
            target_type="item",
            target_id=item_id,
            details=details,
        )
        emit_event(company_id, ABOUT_SET, details)
    return {"item_id": str(item_id), "about": text}


def page_of(company_id: uuid.UUID, today: date, language: str = "en") -> dict[str, Any]:
    """**What Zoya may use**: every finished work with its switch, the clips and the products."""
    posted = posted_on(company_id)
    sections: dict[str, list[dict[str, Any]]] = {"work": [], "clips": [], "products": []}
    for each in sorted(all_material(company_id, today), key=lambda one: _rank(one, posted)):
        row = {
            "type": each.type,
            "id": each.id,
            "kind": each.kind,
            "title": title_of(each, language),
            "line": line_of(each, today, posted.get(each.key, []), language),
            "shape": each.shape,
            "seconds": each.seconds,
            "finished_on": each.finished_on.isoformat() if each.finished_on else None,
            "file_ids": list(each.file_ids),
            "has_link": bool(each.link),
            "can_give_clips": each.can_give_clips,
            "client_work": each.client_work,
            "may_post": each.may_post,
            "posted_on": posted.get(each.key, []),
            "about": each.about,
            "sold": each.sold,
            "from_id": each.from_id,
        }
        section = {"order": "work", "clip": "clips", "item": "products"}[each.type]
        sections[section].append(row)
    return sections


# --- The slots -----------------------------------------------------------------------------


@dataclass(frozen=True)
class Slot:
    id: str
    platform: str
    day: date
    at: str
    # What its formats take: [{"format", "kind", "shapes", "longest_seconds"}]
    takes: list[dict[str, Any]] = field(default_factory=list)


def month_days(month: date) -> list[date]:
    first = month.replace(day=1)
    count = calendar.monthrange(first.year, first.month)[1]
    return [first + timedelta(days=number) for number in range(count)]


def first_of_next(day: date) -> date:
    return (day.replace(day=1) + timedelta(days=32)).replace(day=1)


def slots_of(settings: dict[str, Any], month: date, today: date) -> list[Slot]:
    """For each ticked platform its posts a month, spread over its usual days of the month (every
    n-th one), never before ``today + fewest_days_ahead``; ids S1 ... in date order."""
    rules = plan_rules()
    known = platforms()
    earliest = today + timedelta(days=rules.fewest_days_ahead)
    made: list[tuple[date, int, str, list[dict[str, Any]], str]] = []
    order = {key: number for number, key in enumerate(known)}
    for key, count in (settings.get("platforms") or {}).items():
        platform = known.get(key)
        if platform is None or count < 1:
            continue
        usual = {DAYS.index(day) for day in platform.usual_days}
        days = [each for each in month_days(month) if each.weekday() in usual and each >= earliest]
        if not days:
            continue
        count = min(count, len(days))
        step = len(days) / count
        chosen = [days[int(number * step)] for number in range(count)]
        takes = [
            {
                "format": each.key,
                "kind": kind,
                "shapes": list(each.shapes),
                "longest_seconds": each.longest_seconds,
            }
            for each in platform.formats
            for kind in each.kinds
        ]
        made += [(day, order[key], key, takes, platform.usual_time) for day in chosen]
    made.sort(key=lambda each: (each[0], each[1]))
    made = made[: rules.most_slots]
    return [
        Slot(f"S{number}", key, day, at, takes)
        for number, (day, _, key, takes, at) in enumerate(made, 1)
    ]


def takes_text(slot: Slot, language: str = "en") -> str:
    kinds = list(dict.fromkeys(each["kind"] for each in slot.takes))
    names = []
    for kind in kinds:
        shapes = sorted(
            {shape for each in slot.takes if each["kind"] == kind for shape in each["shapes"]}
        )
        shown = "/".join(
            said(words()["material"]["shapes"][shape], language)
            for shape in shapes
            if shape in words()["material"]["shapes"]
        )
        names.append(f"{said(words()['kinds'][kind], language)} ({shown})")
    joined = said(words()["slots"]["or"], language).join(names)
    return said(words()["slots"]["takes"], language, what=joined)


def _day_text(day: date) -> str:
    return day.strftime("%a %d %b").replace(" 0", " ")


# --- The job: everything the plan reads ------------------------------------------------------


def goals_of(company_id: uuid.UUID, settings: dict[str, Any], material: list[Material]) -> list:
    rules = plan_rules()
    goal = rules.goal(str(settings.get("goal") or "")) or rules.goals[0]
    text = goal.en
    item = settings.get("goal_item_id")
    product = next((each for each in material if each.type == "item" and each.id == item), None)
    if product is not None:
        text = said(words()["goal_product"], "en", goal=goal.en, name=product.title)
    return [{"id": "G1", "key": goal.key, "text": text}]


def facts_of(company_id: uuid.UUID) -> list[dict[str, str]]:
    """The newest lines of what worked (kept by ``social.what_worked``, S46-10), numbered."""
    row = social_settings._row(company_id)
    lines = [
        str(each.get("text") or "")
        for each in (row.attributes or {}).get("what_worked") or []
        if isinstance(each, dict) and each.get("text")
    ]
    return [
        {"id": f"F{number}", "text": text}
        for number, text in enumerate(lines[: plan_rules().most_facts], 1)
    ]


def month_given(company_id: uuid.UUID, month: date, today: date) -> dict[str, Any]:
    """What Zoya's plan reads, made by code: goals, fact lines, slots and material, numbered.
    ``code`` holds what only code needs to keep the plan (sources, days, formats)."""
    settings = social_settings.needed(company_id)
    posted = posted_on(company_id)
    found = allowed(company_id, today)
    slots = slots_of(settings, month, today)
    names = {key: doc.name.en for key, doc in platforms().items()}
    material = []
    code_material = {}
    for number, each in enumerate(found, 1):
        key = f"M{number}"
        line = line_of(each, today, posted.get(each.key, []))
        material.append(
            {
                "id": key,
                "kind": each.kind,
                "text": line,
                "shape": each.shape,
                "seconds": each.seconds,
                "can_give_clips": each.can_give_clips,
                "posted_on": posted.get(each.key, []),
            }
        )
        code_material[key] = {
            "key": each.key,
            "kind": each.kind,
            "text": line,
            "title": title_of(each),
            "about": each.about,
            "shape": each.shape,
            "seconds": each.seconds,
            "source": each.source(),
        }
    return {
        "month": month.isoformat(),
        "goals": goals_of(company_id, settings, found),
        "facts": facts_of(company_id),
        "slots": [
            {
                "id": slot.id,
                "platform": slot.platform,
                "platform_name": names[slot.platform],
                "day": slot.day.isoformat(),
                "day_text": _day_text(slot.day),
                "at": slot.at,
                "takes": slot.takes,
                "takes_text": takes_text(slot),
            }
            for slot in slots
        ],
        "material": material,
        "code": {"material": code_material},
        "language": "en",
    }


def month_of_task(company_id: uuid.UUID, task_id: uuid.UUID, today: date) -> date:
    """The month a run plans: the one the owner asked for, else (by the clock) the next."""
    from app.core.scope import scoped
    from app.models.work import Task

    task = db.session.scalar(scoped(Task, company_id).where(Task.id == task_id))
    asked = (task.input or {}).get("month") if task is not None else None
    if asked:
        try:
            return date.fromisoformat(str(asked)).replace(day=1)
        except ValueError:
            pass
    return first_of_next(today)


def material_job(company_id: uuid.UUID, task_id: uuid.UUID, settings: Any) -> dict[str, Any]:
    """The machine step of ``social_month``: no model, no record changed."""
    from app.services.company.companies import get_company, today_in

    today = today_in(get_company(company_id))
    month = month_of_task(company_id, task_id, today)
    given = month_given(company_id, month, today)
    return given | {
        "headline": f"{len(given['slots'])} slots and {len(given['material'])} pieces to use."
    }
