"""The doubts of a video order, through Support (S38-07, D81, D103).

Code writes the one message that holds all the questions, from the data of each doubt. The owner
copies it and presses "I sent it": only then are the doubts "asked". The client's answer is pasted
and read by the Support agent into the doubts; the owner checks it and presses "Use these
answers". A doubt that nobody answers takes its default after the time that is set, and the client
is told with a short note. The app sends nothing."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

from app.core.errors import AppError, ValidationFailedError
from app.core.history import Actor, audit, emit_event
from app.core.scope import scoped
from app.core.transaction import transaction
from app.extensions import db
from app.packs.video.doubts import answer_within_hours, get_doubt
from app.packs.video.models import VideoDoubt, VideoDoubtMessage

LETTERS = "abcdefgh"
LONGEST_ANSWER = 6000


def _now() -> datetime:
    return datetime.now(UTC)


def doubts_of(company_id: uuid.UUID, enquiry_id: uuid.UUID) -> list[VideoDoubt]:
    return list(
        db.session.scalars(
            scoped(VideoDoubt, company_id)
            .where(VideoDoubt.enquiry_id == enquiry_id)
            .order_by(VideoDoubt.seq)
        )
    )


def messages_of(company_id: uuid.UUID, enquiry_id: uuid.UUID) -> list[VideoDoubtMessage]:
    return list(
        db.session.scalars(
            scoped(VideoDoubtMessage, company_id)
            .where(VideoDoubtMessage.enquiry_id == enquiry_id)
            .order_by(VideoDoubtMessage.seq)
        )
    )


def _label(doubt: VideoDoubt, key: str) -> str:
    return next((each["label"] for each in doubt.choices if each["key"] == key), key)


def _end_of(doubt: VideoDoubt) -> str:
    kind = get_doubt(doubt.key)
    return kind.if_not_answered if kind else _label(doubt, doubt.default).lower()


def compose_ask(doubts: list[VideoDoubt], hours: int) -> str:
    """One message with every question, its choices and what happens without an answer."""
    lines = [
        "Hello! Before we start editing, we have a few small questions.",
        'Please answer with the number and the letter of your choice, for example "1 a".',
        "",
    ]
    for number, doubt in enumerate(doubts, 1):
        lines.append(f"{number}. {doubt.question}")
        for letter, choice in zip(LETTERS, doubt.choices, strict=False):
            lines.append(f"   {letter}) {choice['label']}")
        lines.append(f"   If we do not hear from you, we will {_end_of(doubt)}.")
    days = f"{hours // 24} days" if hours % 24 == 0 and hours > 24 else f"{hours} hours"
    lines += ["", f"Please answer within {days}. Thank you!"]
    return "\n".join(lines)


def compose_note(doubts: list[VideoDoubt]) -> str:
    used = "; ".join(f"{_label(each, each.answer or each.default).lower()}" for each in doubts)
    return (
        "Hello! We did not hear back, so we went ahead with our usual choices: "
        f"{used}.\nIf you want something else, please tell us."
    )


def write_ask_message(company_id: uuid.UUID, enquiry_id: uuid.UUID) -> VideoDoubtMessage | None:
    """The message of the doubts that are found and not asked. Until the owner presses "I sent
    it", the message is rewritten when more doubts are found; after that, a new one."""
    with transaction():
        found = [each for each in doubts_of(company_id, enquiry_id) if each.state == "found"]
        if not found:
            return None
        text = compose_ask(found, answer_within_hours())
        unsent = next(
            (
                each
                for each in reversed(messages_of(company_id, enquiry_id))
                if each.kind == "ask" and each.sent_on is None
            ),
            None,
        )
        if unsent is not None:
            unsent.text = text
            db.session.flush()
            return unsent
        message = VideoDoubtMessage(
            company_id=company_id,
            enquiry_id=enquiry_id,
            kind="ask",
            text=text,
            data_origin="system",
        )
        db.session.add(message)
        db.session.flush()
        audit(
            company_id,
            "video.doubts_message_written",
            actor=Actor.system(),
            target_type="video_doubt_message",
            target_id=message.id,
            details={"doubts": len(found)},
        )
        emit_event(company_id, "video.doubts_message_ready", {"enquiry_id": str(enquiry_id)})
        return message


def on_doubts_ready(event: Any) -> None:
    write_ask_message(event.company_id, uuid.UUID(str(event.payload["enquiry_id"])))


def mark_sent(company_id: uuid.UUID, enquiry_id: uuid.UUID, *, actor: Actor) -> list[VideoDoubt]:
    """The owner says that the message was sent. Only now are the doubts asked (D103)."""
    with transaction():
        waiting = [
            each
            for each in messages_of(company_id, enquiry_id)
            if each.kind == "ask" and each.sent_on is None
        ]
        if not waiting:
            raise AppError("There is no message to send yet.", code="no_message", status=409)
        now = _now()
        asked = [each for each in doubts_of(company_id, enquiry_id) if each.state == "found"]
        waiting[-1].sent_on = now
        for each in asked:
            each.state, each.asked_on = "asked", now
        db.session.flush()
        audit(
            company_id,
            "video.doubts_asked",
            actor=actor,
            target_type="enquiry",
            target_id=enquiry_id,
            details={"doubts": len(asked)},
        )
        emit_event(company_id, "video.doubts_asked", {"enquiry_id": str(enquiry_id)})
        return asked


def paste_answer(
    company_id: uuid.UUID, enquiry_id: uuid.UUID, text: str, *, actor: Actor
) -> VideoDoubtMessage:
    """What the client wrote back. The Support agent reads it into the doubts."""
    text = text.strip()
    if not text:
        raise ValidationFailedError("Paste what the client wrote.")
    if len(text) > LONGEST_ANSWER:
        raise ValidationFailedError("This is too long. Paste the part that answers the questions.")
    with transaction():
        sent = [
            each
            for each in messages_of(company_id, enquiry_id)
            if each.kind == "ask" and each.sent_on is not None
        ]
        if not sent:
            raise AppError("The questions were not sent yet.", code="not_asked", status=409)
        sent[-1].answer_text = text
        for each in doubts_of(company_id, enquiry_id):
            if each.state == "asked":
                each.proposed, each.answer_checked = None, False
        db.session.flush()
        audit(
            company_id,
            "video.doubts_answer_pasted",
            actor=actor,
            target_type="video_doubt_message",
            target_id=sent[-1].id,
            details={},
        )
        emit_event(company_id, "video.doubts_answer_pasted", {"enquiry_id": str(enquiry_id)})
        return sent[-1]


def _settled(company_id: uuid.UUID, enquiry_id: uuid.UUID) -> bool:
    return all(each.state == "answered" for each in doubts_of(company_id, enquiry_id))


def use_answers(
    company_id: uuid.UUID,
    enquiry_id: uuid.UUID,
    *,
    chosen: dict[uuid.UUID, str] | None = None,
    actor: Actor,
) -> list[VideoDoubt]:
    """The owner read what was found in the client's answer and presses "Use these answers".
    ``chosen`` lets the owner change one answer by hand. Nothing is written before this press."""
    chosen = chosen or {}
    with transaction():
        taken = []
        for doubt in doubts_of(company_id, enquiry_id):
            if doubt.state != "asked":
                continue
            answer = chosen.get(doubt.id) or doubt.proposed
            if answer is None:
                continue
            if answer not in {each["key"] for each in doubt.choices}:
                raise ValidationFailedError("That is not one of the choices.")
            doubt.answer, doubt.state, doubt.answered_on = answer, "answered", _now()
            doubt.answer_checked, doubt.defaulted = True, False
            taken.append(doubt)
        if not taken:
            raise AppError("There is no answer to use yet.", code="nothing_to_use", status=409)
        db.session.flush()
        audit(
            company_id,
            "video.doubts_answers_used",
            actor=actor,
            target_type="enquiry",
            target_id=enquiry_id,
            details={"doubts": len(taken)},
        )
        _announce_if_settled(company_id, enquiry_id)
        return taken


def _announce_if_settled(company_id: uuid.UUID, enquiry_id: uuid.UUID) -> None:
    """When no doubt is left open, the workflow that waits for the answers goes on."""
    if _settled(company_id, enquiry_id):
        emit_event(company_id, "video.doubts_answered", {"enquiry_id": str(enquiry_id)})


def apply_defaults(company_id: uuid.UUID, today: Any = None, *, now: datetime | None = None) -> int:
    """Doubts that were asked and not answered in time take their default (D31: code decides).
    The client is told with a short note that the owner sends. Cheap to run every minute."""
    now = now or _now()
    limit = now - timedelta(hours=answer_within_hours())
    late = list(
        db.session.scalars(
            scoped(VideoDoubt, company_id).where(
                VideoDoubt.state == "asked", VideoDoubt.asked_on <= limit
            )
        )
    )
    if not late:
        return 0
    with transaction():
        by_order: dict[uuid.UUID, list[VideoDoubt]] = {}
        for doubt in late:
            doubt.answer, doubt.state, doubt.answered_on = doubt.default, "answered", now
            doubt.defaulted = True
            by_order.setdefault(doubt.enquiry_id, []).append(doubt)
        db.session.flush()
        for enquiry_id, used in by_order.items():
            db.session.add(
                VideoDoubtMessage(
                    company_id=company_id,
                    enquiry_id=enquiry_id,
                    kind="note",
                    text=compose_note(used),
                    data_origin="system",
                )
            )
            audit(
                company_id,
                "video.doubts_defaulted",
                actor=Actor.system(),
                target_type="enquiry",
                target_id=enquiry_id,
                details={"doubts": len(used)},
            )
            emit_event(company_id, "video.doubts_defaulted", {"enquiry_id": str(enquiry_id)})
            _announce_if_settled(company_id, enquiry_id)
    return len(late)


def mark_note_sent(company_id: uuid.UUID, enquiry_id: uuid.UUID, *, actor: Actor) -> None:
    with transaction():
        waiting = [
            each
            for each in messages_of(company_id, enquiry_id)
            if each.kind == "note" and each.sent_on is None
        ]
        if not waiting:
            raise AppError("There is no note to send.", code="no_message", status=409)
        for each in waiting:
            each.sent_on = _now()
        audit(
            company_id,
            "video.doubts_note_sent",
            actor=actor,
            target_type="enquiry",
            target_id=enquiry_id,
            details={},
        )
