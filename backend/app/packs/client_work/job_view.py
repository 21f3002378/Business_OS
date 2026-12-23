"""What the person who does a piece of a job sees: the brief, the details, the link to the
material, their own checklist (S32-04). Never an amount, never the client's contacts."""

from __future__ import annotations

import uuid
from typing import Any

from app.core.errors import ForbiddenError, NotFoundError, ValidationFailedError
from app.core.scope import scoped
from app.core.transaction import transaction
from app.engine.abilities.check import points_of
from app.engine.abilities.lists import checklist_for
from app.extensions import db
from app.models.org import Member
from app.models.work import Task
from app.packs.client_work import orders
from app.packs.client_work.models import JobPiece
from app.packs.client_work.quotes import get_quote
from app.packs.client_work.studio_receivers import brief_of
from app.services.company import people_work
from app.services.records.forms import form_for

CHECKLIST = "video_hand_in"
HIDDEN = ("budget",)
LINK_FIELD = "material"


def piece_of_task(company_id: uuid.UUID, task_id: uuid.UUID) -> JobPiece | None:
    return db.session.scalar(scoped(JobPiece, company_id).where(JobPiece.task_id == task_id))


def _points(company_id: uuid.UUID, piece: JobPiece) -> list[Any]:
    # The company's own version when it has one (S47-03), else the file
    checklist = checklist_for(company_id, CHECKLIST)
    brief = brief_of(company_id, piece.quote_id)
    if checklist is None:
        return []
    return [
        p for p in points_of(checklist, list(brief.must_haves) if brief else []) if p.how == "read"
    ]


def view_of(company_id: uuid.UUID, task_id: uuid.UUID) -> dict[str, Any] | None:
    piece = piece_of_task(company_id, task_id)
    if piece is None:
        return None
    task = db.session.get(Task, task_id)
    brief = brief_of(company_id, piece.quote_id)
    order = orders.order_of(company_id, get_quote(company_id, piece.quote_id).enquiry_id)
    form = form_for(company_id, order.form_key) if order else None
    labels = {each.key: each.label for each in form.fields} if form else {}
    details = [
        {"label": labels.get(key, key), "words": each["words"]}
        for key, each in (order.details if order else {}).items()
        if key not in HIDDEN
    ]
    material = order.details.get(LINK_FIELD, {}).get("words") if order else None
    return {
        "step": piece.title,
        "brief": brief.text if brief else "",
        "details": details,
        "material": material,
        "checklist": [
            {"key": p.key, "text": p.text, "ticked": bool((piece.ticks or {}).get(p.key))}
            for p in _points(company_id, piece)
        ],
        "link": str(task.input.get("link") or "") if task else "",
    }


def set_ticks(
    company_id: uuid.UUID, task_id: uuid.UUID, ticks: dict[str, bool], *, user_id: int
) -> None:
    """The ticks of the person of this piece, kept at once. Nobody else ticks for them."""
    with transaction():
        piece = piece_of_task(company_id, task_id)
        if piece is None or piece.person_id is None:
            raise NotFoundError("We could not find that work.", code="work_not_found")
        person = db.session.get_one(Member, piece.person_id)
        if not people_work.may_do_as_person(company_id, user_id, person):
            raise ForbiddenError("Only the person who has this work can tick its list.")
        allowed = {p.key for p in _points(company_id, piece)}
        if not set(ticks) <= allowed:
            raise ValidationFailedError("That point is not on the list.")
        piece.ticks = {key: bool(value) for key, value in ticks.items()}


def keep_ticks(
    company_id: uuid.UUID, task_id: uuid.UUID, ticks: dict[str, bool], user_id: int
) -> bool:
    """The hook of the core: ticks for work that is a piece of a job; False for other work."""
    if piece_of_task(company_id, task_id) is None:
        return False
    set_ticks(company_id, task_id, ticks, user_id=user_id)
    return True
