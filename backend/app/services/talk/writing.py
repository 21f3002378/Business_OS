"""Writing down what happened: look, save once, undo, list (sprint 11, decision D103).

``look`` says the thing back and writes nothing. ``save`` writes only what the owner saw:
the card is made again inside the transaction and must say the same words, or nothing is
saved. Pressing save twice, or two taps at the same moment, is one tap: the second finds
the rows of the first.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from typing import Any

from sqlalchemy import func, select

from app.core.errors import AppError, NotFoundError, ValidationFailedError
from app.core.history import Actor, audit
from app.core.live import announce
from app.core.pagination import Page, paginate
from app.core.scope import scoped
from app.core.transaction import read_only, transaction
from app.core.writing import (
    Understood,
    WriteKind,
    all_write_kinds,
    register_write_kinds,
    write_kind,
)
from app.engine.packs import enabled_packs
from app.extensions import db
from app.models.written import WrittenDown
from app.services.company.companies import get_company
from app.services.talk.writing_money import MONEY_KINDS

register_write_kinds(*MONEY_KINDS)

MAX_PER_TAP = 5
BECAUSE_LIMIT = 200


@dataclass
class Thing:
    """One thing to write down, as the page sends it."""

    kind: str
    data: dict[str, Any]
    answers: dict[str, str] = field(default_factory=dict)
    # The words of the card that the owner saw (only for saving)
    seen: str = ""


def kinds_for(company_id: uuid.UUID) -> list[WriteKind]:
    """What this company may write down: money always, stock when it has the inventory pack."""
    packs = set(enabled_packs(company_id))
    return [kind for kind in all_write_kinds() if kind.pack is None or kind.pack in packs]


def _kind(company_id: uuid.UUID, key: str) -> WriteKind:
    kind = write_kind(key)
    if kind is None or kind not in kinds_for(company_id):
        raise ValidationFailedError(
            "That cannot be written down here.", fields=[{"field": "kind", "message": key}]
        )
    return kind


def look(company_id: uuid.UUID, thing: Thing) -> tuple[WriteKind, Understood]:
    with read_only():
        company = get_company(company_id)
        kind = _kind(company_id, thing.kind)
        return kind, kind.look(company, dict(thing.data), dict(thing.answers))


def save(
    company_id: uuid.UUID,
    group_id: uuid.UUID,
    things: list[Thing],
    *,
    sentence: str | None,
    user_id: int,
    actor: Actor,
) -> tuple[list[WrittenDown], bool]:
    """Write all things of one tap. Returns the rows and whether this call made them."""
    if not things or len(things) > MAX_PER_TAP:
        raise ValidationFailedError(f"Write down one to {MAX_PER_TAP} things at a time.")
    with transaction():
        # Two taps with the same id at the same moment: the second waits here
        db.session.execute(
            select(func.pg_advisory_xact_lock(func.hashtextextended(str(group_id), 0)))
        )
        existing = list(
            db.session.scalars(
                scoped(WrittenDown, company_id)
                .where(WrittenDown.group_id == group_id)
                .order_by(WrittenDown.position)
            )
        )
        if existing:
            return existing, False
        company = get_company(company_id)
        rows = []
        for position, thing in enumerate(things):
            kind = _kind(company_id, thing.kind)
            found = kind.look(company, dict(thing.data), dict(thing.answers))
            _must_be_ready(found)
            if found.sentence != thing.seen:
                raise AppError(
                    "This changed since you looked at it. Look again.",
                    code="changed",
                    status=409,
                )
            refs = kind.save(company, found, actor)
            row = WrittenDown(
                id=uuid.uuid4(),
                company_id=company_id,
                user_id=user_id,
                group_id=group_id,
                position=position,
                kind=kind.key,
                happened_on=_day(found),
                sentence=(sentence or "").strip()[:2000] or None,
                data={"card": found.sentence, "notes": found.notes, "input": found.data},
                refs=refs,
                data_origin="entered" if not company.is_sample else "generated",
            )
            db.session.add(row)
            rows.append(row)
        db.session.flush()
        for row in rows:
            audit(
                company_id,
                "written.saved",
                actor=actor,
                target_type="written_down",
                target_id=row.id,
                details={"kind": row.kind, "on": row.happened_on, "card": row.data["card"]},
            )
        announce(company_id, "written")
    return rows, True


def _day(found: Understood):
    from datetime import date

    return date.fromisoformat(found.data["on"])


def _must_be_ready(found: Understood) -> None:
    if found.problems:
        raise ValidationFailedError(found.problems[0])
    if found.questions:
        raise ValidationFailedError(found.questions[0].text, code="question_open")


def undo(
    company_id: uuid.UUID, written_id: uuid.UUID, because: str, *, user_id: int, actor: Actor
) -> WrittenDown:
    """Take back what was written down. Nothing is deleted. Refused, with the reason, when
    the goods are used up or something was paid on it that cannot be taken back."""
    because = " ".join(because.split())[:BECAUSE_LIMIT]
    if not because:
        raise ValidationFailedError("Say why it is taken back.")
    with transaction():
        row = db.session.scalar(
            scoped(WrittenDown, company_id)
            .where(WrittenDown.id == written_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        if row is None:
            raise NotFoundError("We could not find that.", code="written_not_found")
        if row.undone_at is not None:
            return row
        company = get_company(company_id)
        write_kind_of = write_kind(row.kind)
        if write_kind_of is None:
            raise AppError("This cannot be taken back.", code="cannot_undo", status=409)
        write_kind_of.undo(company, list(row.refs), actor)
        row.undone_at = func.now()
        row.undone_because = because
        row.undone_by = user_id
        audit(
            company_id,
            "written.undone",
            actor=actor,
            target_type="written_down",
            target_id=row.id,
            details={"kind": row.kind, "because": because},
        )
        announce(company_id, "written")
    db.session.refresh(row)
    return row


def list_written(
    company_id: uuid.UUID, *, cursor: str | None = None, limit: int | None = None
) -> Page:
    return paginate(
        scoped(WrittenDown, company_id),
        [WrittenDown.seq],
        cursor=cursor,
        limit=limit,
        newest_first=True,
    )
