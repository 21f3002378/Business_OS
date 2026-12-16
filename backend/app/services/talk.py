"""The talk of one owner with the head of one company (S10-02, S10-07, S10-08).

Every function takes the company **and** the user: a talk belongs to one person. It is no
business record, so ``forget`` really removes the words, also the copies that the calls
to the model keep. That the owner asked or deleted stays in the history, never the words.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import timedelta
from typing import Any

from sqlalchemy import delete, func, or_, select, update

from app.core.errors import AppError, NotFoundError, ValidationFailedError
from app.core.history import Actor, audit
from app.core.live import announce
from app.core.looks import get_look
from app.core.packs import enabled_packs
from app.core.scope import scoped
from app.core.transaction import transaction
from app.extensions import db
from app.models.history import AuditEntry
from app.models.org import AT_WORK, Member
from app.models.talk import TalkMessage, TalkNote
from app.models.work import Run, RunStep, Task
from app.models.written import WrittenDown
from app.services import asking, posts, tasks
from app.services.companies import get_company, origin_for

TALK = "org.talk"
MOST_TEXT = 1000
MOST_NOTE = 300
MOST_NOTES = 30
PAGE = 30
# Work that may still bring an answer
ANSWERING = ("pending", "ready", "running", "retry_scheduled")
# Nobody wants an answer to a question of long ago
TOO_OLD = timedelta(minutes=5)

NO_HEAD = "There is nobody to talk to in this company."


def head_of(company_id: uuid.UUID) -> Member | None:
    """Who the owner talks to: an AI contact, the one at the top first."""
    return db.session.scalars(
        scoped(Member, company_id)
        .where(Member.kind == "ai", Member.owner_contact, Member.status != "retired")
        .order_by(Member.reports_to_id.is_not(None), Member.sort_order, Member.display_name)
    ).first()


def contacts(company_id: uuid.UUID) -> list[Member]:
    """Everybody the owner may talk to: AI contacts at work, the head first (D114)."""
    return list(
        db.session.scalars(
            scoped(Member, company_id)
            .where(Member.kind == "ai", Member.owner_contact, Member.status.in_(AT_WORK))
            .order_by(Member.reports_to_id.is_not(None), Member.sort_order, Member.display_name)
        )
    )


def contact_of(company_id: uuid.UUID, member_id: uuid.UUID | None) -> Member | None:
    """The one to talk to. None asks for the head. Somebody who is no contact: 404."""
    if member_id is None:
        return head_of(company_id)
    found = next((each for each in contacts(company_id) if each.id == member_id), None)
    if found is None:
        raise NotFoundError("There is nobody like this to talk to.", code="contact_not_found")
    return found


def _stored_id(company_id: uuid.UUID, contact: Member | None) -> uuid.UUID | None:
    """The head is kept as None, so that talks from before this stay with the head."""
    if contact is None:
        return None
    head = head_of(company_id)
    return None if head is not None and head.id == contact.id else contact.id


def cannot_ask(head: Member | None) -> str | None:
    """Why a question cannot be answered by the AI now. None: it can."""
    return NO_HEAD if head is None else tasks.why_not(head, TALK)


# --- Asking -------------------------------------------------------------------------------


def say(
    company_id: uuid.UUID,
    user_id: int,
    text: str,
    request_id: str,
    *,
    actor: Actor,
    member_id: uuid.UUID | None = None,
) -> tuple[TalkMessage, bool]:
    """Keep the question and ask the head to answer it. Returns whether it is new: a message
    that arrives twice with one ``request_id`` is one message."""
    text = text.strip()
    if not text:
        raise ValidationFailedError("Write your question first.")
    if len(text) > MOST_TEXT:
        raise ValidationFailedError(f"Keep a question under {MOST_TEXT:,} characters.")
    with transaction():
        head = contact_of(company_id, member_id)
        if head is not None:
            # Two clicks arrive together: the second one waits here and finds the message
            db.session.execute(select(Member.id).where(Member.id == head.id).with_for_update())
        kept = _by_request(company_id, user_id, request_id)
        if kept is not None:
            return kept, False
        why = cannot_ask(head)
        if why:
            raise AppError(why, code="cannot_ask", status=409)
        _end_old_tries(company_id, user_id, actor)
        if _open_task(company_id, user_id) is not None:
            raise AppError(
                "The last question is still being answered.", code="still_answering", status=409
            )
        message = _keep(
            company_id,
            user_id,
            "owner",
            text,
            request_id=request_id,
            actor=actor,
            member_id=_stored_id(company_id, head),
        )
        task, _ = tasks.create_task(
            company_id,
            type=TALK,
            title="A question",
            member=head,
            actor=actor,
            input={"message_id": message.id},
            idempotency_key=f"talk:{message.id}",
        )
        message.task_id = task.id
        audit(company_id, "talk.asked", actor=actor, target_type="talk_message")
        announce(company_id, "talk.asked")
    return message, True


def ask_ready(
    company_id: uuid.UUID,
    user_id: int,
    question: str,
    text: str,
    details: dict[str, Any],
    request_id: str,
    *,
    actor: Actor,
    member_id: uuid.UUID | None = None,
) -> TalkMessage:
    """Keep a ready question and its answer. Twice with one ``request_id`` is once."""
    with transaction():
        kept = _by_request(company_id, user_id, request_id)
        if kept is None:
            stored = _stored_id(company_id, contact_of(company_id, member_id))
            kept = _keep(
                company_id,
                user_id,
                "owner",
                question,
                request_id=request_id,
                actor=actor,
                member_id=stored,
            )
            found = answer(company_id, user_id, text, details, actor=actor, member_id=stored)
        else:
            later = _mine(company_id, user_id).where(TalkMessage.seq > kept.seq)
            found = db.session.scalars(later.order_by(TalkMessage.seq).limit(1)).one()
    return found


def answer(
    company_id: uuid.UUID,
    user_id: int,
    text: str,
    details: dict[str, Any],
    *,
    actor: Actor,
    task_id: uuid.UUID | None = None,
    request_id: str | None = None,
    member_id: uuid.UUID | None = None,
) -> TalkMessage:
    """Keep what the one who is asked says."""
    with transaction():
        message = _keep(
            company_id,
            user_id,
            "head",
            text,
            details=details,
            task_id=task_id,
            request_id=request_id,
            actor=actor,
            member_id=member_id,
        )
        announce(company_id, "talk.answered")
        # Asked in a chat room: the answer goes into its thread too
        from app.services import chat

        chat.post_talk_answer(company_id, message)
    return message


def asked(company_id: uuid.UUID, message_id: uuid.UUID) -> TalkMessage | None:
    """The question a piece of work is about. None when it was deleted."""
    return db.session.scalar(scoped(TalkMessage, company_id).where(TalkMessage.id == message_id))


def answer_to(message: TalkMessage) -> TalkMessage | None:
    """What the head already said to this question."""
    return (
        db.session.scalars(
            scoped(TalkMessage, message.company_id).where(
                TalkMessage.task_id == message.task_id, TalkMessage.by == "head"
            )
        ).first()
        if message.task_id
        else None
    )


def before(message: TalkMessage, count: int) -> list[TalkMessage]:
    """The last messages of the same talk before this one, the oldest first."""
    found = db.session.scalars(
        _mine(message.company_id, message.user_id)
        .where(TalkMessage.member_id.is_not_distinct_from(message.member_id))
        .where(TalkMessage.seq < message.seq)
        .order_by(TalkMessage.seq.desc())
        .limit(count)
    )
    return list(found)[::-1]


def _keep(
    company_id: uuid.UUID,
    user_id: int,
    by: str,
    text: str,
    *,
    actor: Actor,
    details: dict[str, Any] | None = None,
    task_id: uuid.UUID | None = None,
    request_id: str | None = None,
    member_id: uuid.UUID | None = None,
) -> TalkMessage:
    message = TalkMessage(
        id=uuid.uuid4(),
        company_id=company_id,
        user_id=user_id,
        by=by,
        text=text,
        details=details or {},
        task_id=task_id,
        request_id=request_id,
        member_id=member_id,
        data_origin=origin_for(get_company(company_id), actor),
    )
    db.session.add(message)
    db.session.flush()
    return message


def _mine(company_id: uuid.UUID, user_id: int):
    return scoped(TalkMessage, company_id).where(TalkMessage.user_id == user_id)


def _by_request(company_id: uuid.UUID, user_id: int, request_id: str) -> TalkMessage | None:
    return db.session.scalar(_mine(company_id, user_id).where(TalkMessage.request_id == request_id))


def _open_task(company_id: uuid.UUID, user_id: int) -> Task | None:
    theirs = _mine(company_id, user_id).with_only_columns(TalkMessage.task_id)
    return db.session.scalars(
        scoped(Task, company_id).where(
            Task.type == TALK,
            Task.status.in_(ANSWERING),
            Task.id.in_(theirs),
            _not_lost(),
        )
    ).first()


def _not_lost():
    """A worker that died leaves its question "running" until its lease ends. After TOO_OLD
    nobody waits for it any more, so it must not block the next one."""
    return or_(Task.status != "running", Task.created_at >= tasks.now_utc() - TOO_OLD)


def _end_old_tries(company_id: uuid.UUID, user_id: int, actor: Actor) -> None:
    """A question that nobody answered in time is not answered any more."""
    theirs = _mine(company_id, user_id).with_only_columns(TalkMessage.task_id)
    old = db.session.scalars(
        scoped(Task, company_id)
        .where(Task.type == TALK, Task.status.in_(("pending", "ready", "retry_scheduled")))
        .where(Task.id.in_(theirs), Task.created_at < tasks.now_utc() - TOO_OLD)
        .with_for_update()
    ).all()
    for task in old:
        task.status, task.status_reason = "cancelled", "It was not answered in time."
        task.next_attempt_at = None
    db.session.flush()


# --- Reading ------------------------------------------------------------------------------


@dataclass(frozen=True)
class Answering:
    task_id: uuid.UUID
    # What is being looked at, in the order it happened
    looked_at: list[str]


@dataclass(frozen=True)
class Talk:
    messages: list[TalkMessage]
    # There are older ones than the first of these
    more: bool
    answering: Answering | None
    head: Member | None
    why_not: str | None


def read(
    company_id: uuid.UUID,
    user_id: int,
    *,
    before_seq: int | None = None,
    member_id: uuid.UUID | None = None,
) -> Talk:
    contact = contact_of(company_id, member_id)
    query = _mine(company_id, user_id).where(
        TalkMessage.member_id.is_not_distinct_from(_stored_id(company_id, contact))
    )
    if before_seq is not None:
        query = query.where(TalkMessage.seq < before_seq)
    found = list(db.session.scalars(query.order_by(TalkMessage.seq.desc()).limit(PAGE + 1)))
    head = contact
    task = _open_task(company_id, user_id)
    if task is not None and task.created_at < tasks.now_utc() - TOO_OLD:
        task = None
    return Talk(
        messages=found[:PAGE][::-1],
        more=len(found) > PAGE,
        answering=Answering(task.id, _looked_at(company_id, task.id)) if task else None,
        head=head,
        why_not=cannot_ask(head),
    )


def _looked_at(company_id: uuid.UUID, task_id: uuid.UUID) -> list[str]:
    names = db.session.scalars(
        select(RunStep.name)
        .join(Run, Run.id == RunStep.run_id)
        .where(RunStep.company_id == company_id, Run.company_id == company_id)
        .where(Run.task_id == task_id, RunStep.name.like("look:%"))
        .order_by(RunStep.created_at, RunStep.seq)
    )
    looks = (get_look(name.removeprefix("look:")) for name in names)
    return list(dict.fromkeys(look.label for look in looks if look))


# --- Telling the head --------------------------------------------------------------------


def tell_head(
    company_id: uuid.UUID, user_id: int, message_id: uuid.UUID, *, actor: Actor
) -> TalkMessage:
    """One line of a talk with somebody else goes into the talk with the head, written by code
    with the words exactly as they stand. The head decides nothing because of it (S18-04)."""
    with transaction():
        line = db.session.scalar(_mine(company_id, user_id).where(TalkMessage.id == message_id))
        if line is None:
            raise NotFoundError("We could not find that line.", code="message_not_found")
        if line.member_id is None:
            raise AppError(
                "This is the talk with the head already.", code="already_with_head", status=409
            )
        who = db.session.get(Member, line.member_id)
        name = f"{who.display_name} ({who.title})" if who else "a colleague"
        told = _keep(
            company_id,
            user_id,
            "owner",
            f"Agreed with {name}: «{line.text}»",
            actor=actor,
            details={"told_from": str(line.id)},
        )
        audit(
            company_id,
            "talk.told_head",
            actor=actor,
            target_type="talk_message",
            target_id=told.id,
            details={"member_id": line.member_id},
        )
        announce(company_id, "talk.told_head")
    return told


# --- Forgetting ---------------------------------------------------------------------------


def forget(company_id: uuid.UUID, user_id: int, *, actor: Actor) -> int:
    """Delete the talk of this owner, and every copy of its words. The work that was done
    and what it cost stay. Returns how many messages are gone."""
    with transaction():
        theirs = _mine(company_id, user_id).with_only_columns(TalkMessage.task_id)
        work = db.session.scalars(
            scoped(Task, company_id).where(Task.type == TALK, Task.id.in_(theirs)).with_for_update()
        ).all()
        lost = tasks.now_utc() - TOO_OLD
        if any(task.status == "running" and task.created_at >= lost for task in work):
            raise AppError(
                "The last question is being answered. Try again in a moment.",
                code="still_answering",
                status=409,
            )
        ids = [task.id for task in work]
        for task in work:
            if task.status not in tasks.FINISHED:
                task.status, task.next_attempt_at = "cancelled", None
            task.result, task.checkpoint, task.status_reason = None, None, None
        runs = select(Run.id).where(Run.company_id == company_id, Run.task_id.in_(ids))
        db.session.execute(
            update(RunStep)
            .where(RunStep.company_id == company_id, RunStep.run_id.in_(runs))
            .values(input=None, output=None, error=None)
            .execution_options(synchronize_session=False)
        )
        db.session.execute(
            update(Run)
            .where(Run.company_id == company_id, Run.task_id.in_(ids))
            .values(error=None)
            .execution_options(synchronize_session=False)
        )
        gone = db.session.execute(
            delete(TalkMessage)
            .where(TalkMessage.company_id == company_id, TalkMessage.user_id == user_id)
            .execution_options(synchronize_session=False)
        ).rowcount
        audit(company_id, "talk.deleted", actor=actor, details={"messages": gone})
        announce(company_id, "talk.deleted")
    return gone


# --- What became of the cards ---------------------------------------------------------------


def card_states(
    company_id: uuid.UUID, messages: list[TalkMessage]
) -> tuple[dict[str, list[WrittenDown]], dict[str, list[Member]]]:
    """For the cards of these messages: what was saved from each and who was added, by the
    number (group id) of the card."""
    writes, adds = set(), set()
    for message in messages:
        details = message.details or {}
        if (details.get("card") or {}).get("group_id"):
            writes.add(details["card"]["group_id"])
        for kind in ("people_card", "team_card"):
            if (details.get(kind) or {}).get("group_id"):
                adds.add(details[kind]["group_id"])
    saved: dict[str, list[WrittenDown]] = {}
    if writes:
        rows = db.session.scalars(
            scoped(WrittenDown, company_id)
            .where(WrittenDown.group_id.in_([uuid.UUID(each) for each in writes]))
            .order_by(WrittenDown.position)
        )
        for row in rows:
            saved.setdefault(str(row.group_id), []).append(row)
    added: dict[str, list[Member]] = {}
    if adds:
        entries = list(
            db.session.scalars(
                scoped(AuditEntry, company_id).where(
                    AuditEntry.action.in_(("people.added_many", "team.planned")),
                    AuditEntry.details["group_id"].as_string().in_(adds),
                )
            )
        )
        ids = {uuid.UUID(each) for entry in entries for each in entry.details["member_ids"]}
        members = {
            each.id: each
            for each in db.session.scalars(scoped(Member, company_id).where(Member.id.in_(ids)))
        }
        for entry in entries:
            found = [members.get(uuid.UUID(each)) for each in entry.details["member_ids"]]
            added[entry.details["group_id"]] = [each for each in found if each is not None]
    return saved, added


def drop_card(
    company_id: uuid.UUID, user_id: int, message_id: uuid.UUID, *, actor: Actor
) -> TalkMessage:
    """Remember that the owner said "Not right", so the card does not come back."""
    with transaction():
        message = db.session.scalar(
            scoped(TalkMessage, company_id).where(
                TalkMessage.id == message_id, TalkMessage.user_id == user_id
            )
        )
        details = (message.details or {}) if message is not None else {}
        if message is None or not (
            details.get("card") or details.get("people_card") or details.get("team_card")
        ):
            raise NotFoundError("We could not find that message.", code="message_not_found")
        message.details = {**details, "card_dropped": True}
        audit(company_id, "talk.card_dropped", actor=actor, target_type="talk_message")
        announce(company_id, "talk.card_dropped")
    return message


# --- What the owner keeps for the head to remember ------------------------------------------


def notes(company_id: uuid.UUID, user_id: int) -> list[TalkNote]:
    query = scoped(TalkNote, company_id).where(TalkNote.user_id == user_id)
    return list(db.session.scalars(query.order_by(TalkNote.created_at, TalkNote.id)))


def add_note(company_id: uuid.UUID, user_id: int, text: str, *, actor: Actor) -> TalkNote:
    text = " ".join(text.split())
    if not text:
        raise ValidationFailedError("Write what should be remembered.")
    if len(text) > MOST_NOTE:
        raise ValidationFailedError(f"Keep a note under {MOST_NOTE} characters.")
    with transaction():
        kept = notes(company_id, user_id)
        same = next((note for note in kept if note.text == text), None)
        if same is not None:
            return same
        if len(kept) >= MOST_NOTES:
            raise AppError(
                f"There are {MOST_NOTES} notes already. Delete one first.",
                code="too_many_notes",
                status=409,
            )
        note = TalkNote(
            id=uuid.uuid4(),
            company_id=company_id,
            user_id=user_id,
            text=text,
            data_origin=origin_for(get_company(company_id), actor),
        )
        db.session.add(note)
        audit(company_id, "talk.note_saved", actor=actor, target_type="talk_note")
        announce(company_id, "talk.note")
    return note


def delete_note(company_id: uuid.UUID, user_id: int, note_id: uuid.UUID, *, actor: Actor) -> None:
    with transaction():
        note = db.session.scalar(
            scoped(TalkNote, company_id).where(TalkNote.id == note_id, TalkNote.user_id == user_id)
        )
        if note is None:
            raise NotFoundError("We could not find that note.", code="note_not_found")
        db.session.delete(note)
        audit(company_id, "talk.note_deleted", actor=actor, target_type="talk_note")
        announce(company_id, "talk.note")


def count_notes(company_id: uuid.UUID, user_id: int) -> int:
    return db.session.scalar(
        select(func.count())
        .select_from(TalkNote)
        .where(TalkNote.company_id == company_id, TalkNote.user_id == user_id)
    )


# --- What can be started from an answer -----------------------------------------------------


@dataclass(frozen=True)
class Offer:
    """A button under an answer. Nothing starts without the owner's click."""

    key: str
    label: str
    # "work": POST /tasks with member_id and type. "page": go to ``to``. "hire": the box
    kind: str
    member_id: uuid.UUID | None = None
    type: str | None = None
    to: str | None = None


def offers_for(head: Member) -> list[Offer]:
    found = [
        Offer(
            f"work:{request.work.key}",
            request.work.button,
            "work",
            member_id=head.id,
            type=request.work.key,
        )
        for request in asking.requests_to(head)
    ]
    if head.role_key == "product_manager":
        # The owner picks the job on the Clients page, where its plan is (S18-05)
        found.append(Offer("split_job", "Split a job", "page", to="/clients"))
        return list({offer.key: offer for offer in found}.values())
    if "client_work" in enabled_packs(head.company_id):
        waiting = posts.missing_for(head.company_id, "quote")
        if waiting:
            # The process waits for a post: the way forward is to add it (D124)
            found.append(
                Offer(
                    f"add_post:{waiting[0]}",
                    f"Add a {posts.title_of(waiting[0])}",
                    "page",
                    to="/control/team",
                )
            )
        else:
            found.append(Offer("quote", "Prepare a quote", "page", to="/clients"))
    month = "/money/report?kind=month&back=0"
    quarter = "/money/report?kind=quarter&back=1"
    found += [
        Offer("report_month", "Report of this month", "page", to=month),
        Offer("report_quarter", "Report of last quarter", "page", to=quarter),
        Offer("hire", "Hire somebody", "hire"),
    ]
    return list({offer.key: offer for offer in found}.values())
