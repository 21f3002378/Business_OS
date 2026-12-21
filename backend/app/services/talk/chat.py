"""The company chat (sprint 19).

* Rooms are made by code: one for the company, one for each department with people in it, one
  for each accepted job. Who is in a room is decided by rule: the owner reads all; a person sees
  the company room, the room of their department (and of the departments below them) and the job
  rooms they were put in.
* Messages are business records and are never deleted.
* An AI employee never chats. Every line it "posts" is written here, by code, from a saved
  record (a task, a request), and one record gives one line (``dedupe_key``).
* A message never approves anything (D81): approvals stay buttons on cards.
"""

from __future__ import annotations

import re
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from app.core.errors import (
    AppError,
    ForbiddenError,
    NotFoundError,
    ValidationFailedError,
)
from app.core.history import Actor
from app.core.live import announce
from app.core.scope import scoped
from app.core.transaction import transaction
from app.extensions import db
from app.models.chat import (
    LONGEST_MESSAGE,
    ChatMember,
    ChatMessage,
    ChatRead,
    ChatRoom,
)
from app.models.history import Event
from app.models.org import Department, Member
from app.models.talk import TalkMessage
from app.models.work import Task
from app.services.company import people_work
from app.services.company.companies import get_company

COMPANY_KEY = "company"
MOST_MESSAGES = 200
# The only AI employees who answer a free question in a room (S19-08)
ANSWERING_ROLES = ("product_manager",)


@dataclass(frozen=True)
class Who:
    """A person who is in a room, and what this reader may do with them."""

    member: Member
    requests: list  # kinds of work an owner may ask this AI for (buttons)
    may_give: bool  # this reader may give this person work


# --- Rooms ---------------------------------------------------------------------------------


def _room(
    company_id: uuid.UUID,
    key: str,
    kind: str,
    title: str,
    *,
    department_id: uuid.UUID | None = None,
    quote_id: uuid.UUID | None = None,
) -> ChatRoom:
    found = db.session.scalar(scoped(ChatRoom, company_id).where(ChatRoom.key == key))
    if found is not None:
        return found
    try:
        with db.session.begin_nested():
            room = ChatRoom(
                id=uuid.uuid4(),
                company_id=company_id,
                key=key,
                kind=kind,
                title=title[:160],
                department_id=department_id,
                quote_id=quote_id,
                data_origin="system",
            )
            db.session.add(room)
            db.session.flush()
        return room
    except IntegrityError:
        return db.session.scalars(scoped(ChatRoom, company_id).where(ChatRoom.key == key)).one()


def company_room(company_id: uuid.UUID) -> ChatRoom:
    return _room(company_id, COMPANY_KEY, "company", get_company(company_id).name)


def department_room(company_id: uuid.UUID, department_id: uuid.UUID) -> ChatRoom:
    dept = db.session.scalars(
        scoped(Department, company_id).where(Department.id == department_id)
    ).one()
    return _room(
        company_id, f"department:{dept.id}", "department", dept.name, department_id=dept.id
    )


def job_room(company_id: uuid.UUID, quote_id: uuid.UUID, title: str) -> ChatRoom:
    return _room(company_id, f"job:{quote_id}", "job", title, quote_id=quote_id)


def add_to_job_room(company_id: uuid.UUID, room: ChatRoom, member_id: uuid.UUID) -> None:
    already = db.session.scalar(
        scoped(ChatMember, company_id).where(
            ChatMember.room_id == room.id, ChatMember.member_id == member_id
        )
    )
    if already is None:
        db.session.add(
            ChatMember(
                id=uuid.uuid4(),
                company_id=company_id,
                room_id=room.id,
                member_id=member_id,
                data_origin="system",
            )
        )
        db.session.flush()


def room_for_key(company_id: uuid.UUID, key: str | None, assignee: Member | None) -> ChatRoom:
    """Where the lines about a task belong: the room it was given in, else the department of
    the one who does it, else the company room."""
    if key:
        found = db.session.scalar(scoped(ChatRoom, company_id).where(ChatRoom.key == key))
        if found is not None:
            return found
    if assignee is not None and assignee.department_id is not None:
        return department_room(company_id, assignee.department_id)
    return company_room(company_id)


def _is_owner(company_id: uuid.UUID, user_id: int) -> bool:
    return people_work._is_owner(company_id, user_id)


def _below_or_equal(company_id: uuid.UUID, user_id: int, department_id: uuid.UUID) -> bool:
    """The reader works in this department, or is above somebody who does."""
    me = people_work.member_of(company_id, user_id)
    if me is None:
        return False
    if me.department_id == department_id:
        return True
    inside = db.session.scalars(
        scoped(Member, company_id).where(
            Member.department_id == department_id, Member.status != "retired"
        )
    ).all()
    return any(people_work.is_above(company_id, user_id, person) for person in inside)


def _may_read(company_id: uuid.UUID, user_id: int, room: ChatRoom, *, owner: bool) -> bool:
    if owner or room.kind == "company":
        return True
    if room.kind == "department":
        return _below_or_equal(company_id, user_id, room.department_id)
    me = people_work.member_of(company_id, user_id)
    if me is None:
        return False
    return (
        db.session.scalar(
            select(ChatMember.id).where(
                ChatMember.company_id == company_id,
                ChatMember.room_id == room.id,
                ChatMember.member_id == me.id,
            )
        )
        is not None
    )


def _make_department_rooms(company_id: uuid.UUID) -> None:
    ids = db.session.scalars(
        select(Member.department_id)
        .where(
            Member.company_id == company_id,
            Member.department_id.is_not(None),
            Member.status != "retired",
        )
        .distinct()
    ).all()
    for department_id in ids:
        department_room(company_id, department_id)


def rooms_of(company_id: uuid.UUID, user_id: int) -> list[ChatRoom]:
    owner = _is_owner(company_id, user_id)
    company_room(company_id)
    _make_department_rooms(company_id)
    rooms = db.session.scalars(
        scoped(ChatRoom, company_id)
        .where(ChatRoom.archived_at.is_(None))
        .order_by(ChatRoom.kind != "company", ChatRoom.kind, ChatRoom.title)
    ).all()
    return [room for room in rooms if _may_read(company_id, user_id, room, owner=owner)]


def get_room(company_id: uuid.UUID, user_id: int, room_id: uuid.UUID) -> ChatRoom:
    """A room this login may read. Any other is "not found", as for another company."""
    room = db.session.scalar(scoped(ChatRoom, company_id).where(ChatRoom.id == room_id))
    if room is None or not _may_read(
        company_id, user_id, room, owner=_is_owner(company_id, user_id)
    ):
        raise NotFoundError("We could not find that room.", code="room_not_found")
    return room


# --- Messages ------------------------------------------------------------------------------


def messages(
    company_id: uuid.UUID, user_id: int, room_id: uuid.UUID, *, after_seq: int = 0
) -> tuple[ChatRoom, list[ChatMessage]]:
    room = get_room(company_id, user_id, room_id)
    query = scoped(ChatMessage, company_id).where(
        ChatMessage.room_id == room.id, ChatMessage.seq > after_seq
    )
    if not _is_owner(company_id, user_id):
        query = query.where(ChatMessage.owner_only.is_(False))
    rows = db.session.scalars(query.order_by(ChatMessage.seq).limit(MOST_MESSAGES)).all()
    return room, list(rows)


def unread_of(company_id: uuid.UUID, user_id: int, room: ChatRoom) -> int:
    read = db.session.scalar(
        scoped(ChatRead, company_id).where(ChatRead.room_id == room.id, ChatRead.user_id == user_id)
    )
    query = scoped(ChatMessage, company_id).where(
        ChatMessage.room_id == room.id,
        ChatMessage.seq > (read.last_read_seq if read else 0),
        ChatMessage.by_user_id.is_distinct_from(user_id),
    )
    if not _is_owner(company_id, user_id):
        query = query.where(ChatMessage.owner_only.is_(False))
    return db.session.scalar(select(func.count()).select_from(query.subquery())) or 0


def read_up_to(company_id: uuid.UUID, user_id: int, room_id: uuid.UUID, seq: int) -> None:
    with transaction():
        room = get_room(company_id, user_id, room_id)
        row = db.session.scalar(
            scoped(ChatRead, company_id)
            .where(ChatRead.room_id == room.id, ChatRead.user_id == user_id)
            .with_for_update()
        )
        if row is None:
            db.session.add(
                ChatRead(
                    id=uuid.uuid4(),
                    company_id=company_id,
                    room_id=room.id,
                    user_id=user_id,
                    last_read_seq=max(seq, 0),
                    data_origin="system",
                )
            )
        elif seq > row.last_read_seq:
            row.last_read_seq = seq


def _clean(text: str) -> str:
    return text.replace("\x00", "").strip()


def post_line(
    company_id: uuid.UUID,
    room: ChatRoom,
    text: str,
    *,
    kind: str = "text",
    by_member_id: uuid.UUID | None = None,
    by_user_id: int | None = None,
    task_id: uuid.UUID | None = None,
    approval_id: uuid.UUID | None = None,
    owner_only: bool = False,
    dedupe_key: str | None = None,
    thread_id: uuid.UUID | None = None,
    details: dict[str, Any] | None = None,
    at: datetime | None = None,
) -> ChatMessage | None:
    """One line. A line from the same record twice is one line (None the second time)."""
    if dedupe_key is not None:
        exists = db.session.scalar(
            select(ChatMessage.id).where(
                ChatMessage.company_id == company_id, ChatMessage.dedupe_key == dedupe_key
            )
        )
        if exists is not None:
            return None
    if thread_id is None and task_id is not None and kind != "work":
        thread_id = db.session.scalar(
            select(ChatMessage.id).where(
                ChatMessage.company_id == company_id,
                ChatMessage.room_id == room.id,
                ChatMessage.task_id == task_id,
                ChatMessage.kind == "work",
            )
        )
    message = ChatMessage(
        id=uuid.uuid4(),
        company_id=company_id,
        room_id=room.id,
        thread_id=thread_id,
        by_member_id=by_member_id,
        by_user_id=by_user_id,
        kind=kind,
        text=text[:LONGEST_MESSAGE],
        task_id=task_id,
        approval_id=approval_id,
        owner_only=owner_only,
        dedupe_key=dedupe_key,
        details=details or {},
        data_origin="system" if by_user_id is None else "entered",
    )
    if at is not None:
        message.created_at = at
    db.session.add(message)
    db.session.flush()
    announce(company_id, "chat.message")
    return message


def _is_named(member: Member, text: str) -> bool:
    """Whether the text calls this member with "@Name" or "@First"."""
    names = [member.display_name, *member.display_name.split()[:1]]
    return any(name and re.search(rf"(?<!\w)@{re.escape(name)}\b", text, re.I) for name in names)


def answering(company_id: uuid.UUID) -> list[Member]:
    """Who answers a question in a room: the CEO first, then a product manager."""
    from app.services.talk import talk

    head = talk.head_of(company_id)
    found = [
        each
        for each in talk.contacts(company_id)
        if each.role_key in ANSWERING_ROLES and each.id != (head.id if head else None)
    ]
    return [head, *found] if head else found


def _silent_employee(company_id: uuid.UUID, text: str) -> Member | None:
    """An AI employee who is called by name but does not answer in rooms."""
    speaking = {each.id for each in answering(company_id)}
    members = db.session.scalars(
        scoped(Member, company_id)
        .where(Member.kind == "ai", Member.status != "retired")
        .order_by(Member.sort_order, Member.display_name)
    )
    return next(
        (each for each in members if each.id not in speaking and _is_named(each, text)), None
    )


def _say_who_answers(
    company_id: uuid.UUID, user_id: int, room: ChatRoom, message: ChatMessage, member: Member
) -> None:
    """A fixed line of the app, without a speaker and without a model (D137)."""
    from app.services.talk import talk

    name = member.display_name
    head = talk.head_of(company_id)
    if not _is_owner(company_id, user_id):
        words = f"{name} does not answer here. Please tell the owner."
    elif head is not None:
        words = (
            f"{name} answers through {head.display_name}. Write @{head.display_name} and your "
            f"question, or give {name} work with the buttons below."
        )
    else:
        words = f"{name} does not answer here. Give {name} work with the buttons below."
    post_line(company_id, room, words, thread_id=message.id, dedupe_key=f"mention:{message.id}")


def _mentioned(company_id: uuid.UUID, text: str) -> Member | None:
    """The CEO or a product manager, when the text starts a question to them with "@Name"."""
    from app.services.talk import talk

    head = talk.head_of(company_id)
    for contact in talk.contacts(company_id):
        if contact.id != (head.id if head else None) and contact.role_key not in ANSWERING_ROLES:
            continue
        first = contact.display_name.split()[0] if contact.display_name else ""
        if re.search(rf"(?<!\w)@{re.escape(contact.display_name)}\b", text, re.I) or (
            first and re.search(rf"(?<!\w)@{re.escape(first)}\b", text, re.I)
        ):
            return contact
    return None


def write(
    company_id: uuid.UUID, user_id: int, room_id: uuid.UUID, text: str, *, actor: Actor
) -> ChatMessage:
    """A person writes. The words are kept as they are and do nothing else: "approve it" is
    only text (D81). A question to the CEO or the product manager is answered, for the owner;
    anybody else gets a fixed line saying so."""
    text = _clean(text)
    if not text:
        raise ValidationFailedError("Write something first.")
    if len(text) > LONGEST_MESSAGE:
        raise ValidationFailedError(f"Keep a message under {LONGEST_MESSAGE:,} characters.")
    with transaction():
        room = get_room(company_id, user_id, room_id)
        message = post_line(company_id, room, text, by_user_id=user_id)
        contact = _mentioned(company_id, text)
        if contact is None and (silent := _silent_employee(company_id, text)) is not None:
            _say_who_answers(company_id, user_id, room, message, silent)
    if contact is not None:
        # After the commit: the talk may refuse ("still answering"), and a refusal inside this
        # transaction would have marked it broken and thrown the owner's own line away (S29-01)
        _answer_mention(company_id, user_id, room, message, contact, text, actor=actor)
    return message


def _answer_mention(
    company_id, user_id, room, message: ChatMessage, contact: Member, text: str, *, actor: Actor
) -> None:
    from app.services.talk import talk

    name = contact.display_name

    def say(words: str) -> None:
        with transaction():
            post_line(
                company_id,
                room,
                words,
                by_member_id=contact.id,
                thread_id=message.id,
                dedupe_key=f"mention:{message.id}",
            )

    if not _is_owner(company_id, user_id):
        say(f"Only the owner can ask {name} here. Tell the owner what you need.")
        return
    try:
        asked, _ = talk.say(
            company_id,
            user_id,
            text,
            f"chat:{message.id}",
            actor=actor,
            member_id=contact.id,
        )
    except AppError as problem:
        say(str(problem))
        return
    with transaction():
        kept = db.session.get(ChatMessage, message.id)
        kept.details = {"talk_message_id": str(asked.id), "contact_id": str(contact.id)}


def post_talk_answer(company_id: uuid.UUID, answer: Any) -> None:
    """The one who was asked in a room has answered: the words go into the thread, with the
    name. They are what the talk produced, after all its checks, and nothing else."""
    if answer.task_id is None:
        return
    question = db.session.scalar(
        scoped(TalkMessage, company_id).where(
            TalkMessage.task_id == answer.task_id, TalkMessage.by == "owner"
        )
    )
    if question is None:
        return
    root = db.session.scalar(
        scoped(ChatMessage, company_id).where(
            ChatMessage.details["talk_message_id"].astext == str(question.id)
        )
    )
    if root is None:
        return
    room = db.session.get(ChatRoom, root.room_id)
    contact = db.session.get(Member, uuid.UUID(root.details["contact_id"]))
    post_line(
        company_id,
        room,
        answer.text,
        by_member_id=contact.id if contact else None,
        thread_id=root.id,
        dedupe_key=f"answer:{answer.id}",
        owner_only=True,
    )


# --- Who is in a room, and giving work -----------------------------------------------------


def people_in(company_id: uuid.UUID, user_id: int, room: ChatRoom) -> list[Who]:
    from app.services.work import asking

    owner = _is_owner(company_id, user_id)
    if room.kind == "department":
        found = scoped(Member, company_id).where(Member.department_id == room.department_id)
    elif room.kind == "job":
        ids = select(ChatMember.member_id).where(
            ChatMember.company_id == company_id, ChatMember.room_id == room.id
        )
        found = scoped(Member, company_id).where(
            Member.id.in_(ids) | (Member.kind == "ai") & Member.owner_contact
        )
    else:
        found = scoped(Member, company_id)
    rows = db.session.scalars(
        found.where(Member.status != "retired").order_by(Member.sort_order, Member.display_name)
    ).all()
    out: list[Who] = []
    nearest = asking.contacts(company_id) if owner else {}
    by_contact: dict[uuid.UUID, list] = {}
    for member in rows:
        if member.kind == "ai":
            requests = []
            if owner and member.owner_contact:
                requests = asking.requests_to(member)
            elif owner and (contact := nearest.get(member.id)) is not None:
                # What the contact may be asked for and this employee does itself
                if contact.id not in by_contact:
                    by_contact[contact.id] = asking.requests_to(contact)
                requests = [r for r in by_contact[contact.id] if r.done_by.id == member.id]
            out.append(Who(member, requests, False))
        else:
            out.append(
                Who(member, [], people_work.is_above(company_id, user_id, member))
                if member.user_id != user_id
                else Who(member, [], False)
            )
    return out


def give_work(
    company_id: uuid.UUID,
    user_id: int,
    room_id: uuid.UUID,
    member_id: uuid.UUID,
    *,
    type: str | None,
    title: str | None,
    note: str | None,
    actor: Actor,
) -> ChatMessage:
    """Give work in a room. An AI employee gets one of its kinds of work (a button, owner only);
    a person gets a title, if the giver is above them. The line opens a thread."""
    from app.services.work import asking

    with transaction():
        room = get_room(company_id, user_id, room_id)
        who = next(
            (each for each in people_in(company_id, user_id, room) if each.member.id == member_id),
            None,
        )
        if who is None:
            raise NotFoundError("This person is not in this room.", code="member_not_in_room")
        member = who.member
        if member.kind == "ai":
            if not _is_owner(company_id, user_id):
                raise ForbiddenError("Only the owner asks an AI employee for work.")
            if not type:
                raise ValidationFailedError("Choose the work.")
            task, is_new = asking.ask_member(company_id, member.id, type, actor=actor)
        else:
            if not title:
                raise ValidationFailedError("Say what the work is.")
            task = people_work.give_work(
                company_id, member.id, title=title, note=note, user_id=user_id
            )
            is_new = True
        if is_new:
            task.input = {**task.input, "chat_room": room.key}
        line = post_line(
            company_id,
            room,
            f"{member.display_name}: {task.title}",
            kind="work",
            by_user_id=user_id,
            task_id=task.id,
            dedupe_key=f"given:{task.id}",
        )
        if line is None:
            # Pressed twice: the first line stands, and nobody starts the same work again
            line = db.session.scalars(
                scoped(ChatMessage, company_id).where(ChatMessage.dedupe_key == f"given:{task.id}")
            ).one()
    return line


def task_status_of(company_id: uuid.UUID, task_id: uuid.UUID | None) -> str | None:
    if task_id is None:
        return None
    return db.session.scalar(select(Task.status).where(Task.id == task_id))


# --- What AI employees "say": lines written by code from saved records ---------------------

LINES = {
    "task.done": "{name} finished: {title}",
    "task.cancelled": "{name} stopped: {title}",
    "work.given": "{name} got work: {title}",
    "work.start": "{name} started: {title}",
    "work.hand_in": "{name} handed in: {title}",
    "work.accept": "Accepted: {title}",
    "work.send_back": "Sent back to {name}: {title}",
    "work.take_back": "{name} took back: {title}",
}


# What the history of a sample company says in its chat. No names and no amounts
SAMPLE_LINES = {
    "inv.purchase_order_placed": "An order to a supplier went out.",
    "inv.purchase_order_received": "Materials arrived and were counted in.",
    "inv.payout_received": "A shop platform paid out.",
    # A business that makes products sells and sends orders more than anything else (review 3)
    "inv.sales_order_created": "A customer ordered.",
    "inv.sales_order_delivered": "An order went out to the customer.",
    "cw.enquiry_added": "A new enquiry came in.",
    "cw.quote_saved": "A quote is ready.",
    "cw.quote_accepted": "A client said yes to a quote.",
    "cw.part_done": "A part of a job is finished.",
    "cw.invoice_saved": "An invoice was written.",
    "ledger.entry_recorded": "Money was written down.",
}
MOST_SAMPLE_LINES = 40
# Many and alike: only when nothing else says what happened
MONEY = "ledger.entry_recorded"
# The department room that also gets the line, when the company has that department
SAMPLE_DEPARTMENT = {
    "inv.purchase_order_placed": "procurement",
    "inv.purchase_order_received": "inventory",
    "inv.payout_received": "finance",
    "inv.sales_order_created": "sales",
    "inv.sales_order_delivered": "delivery",
    "cw.enquiry_added": "sales",
    "cw.quote_saved": "sales",
    "cw.quote_accepted": "sales",
    "cw.invoice_saved": "finance",
}


def _sample_room(company_id: uuid.UUID, event_type: str) -> ChatRoom:
    key = SAMPLE_DEPARTMENT.get(event_type)
    department = (
        db.session.scalar(scoped(Department, company_id).where(Department.key == key))
        if key
        else None
    )
    return department_room(company_id, department.id) if department else company_room(company_id)


def lines_from_saved_events(company_id: uuid.UUID, days: int = 7) -> int:
    """The chat lines of a sample company from what is saved of its last days, each with the
    time of its event. The history of a sample never passes the dispatcher (D23), so without
    this its chat is empty. Running it again adds nothing. Returns how many lines are new."""
    if not get_company(company_id).is_sample:
        return 0
    added = 0
    with transaction():
        since = datetime.now(UTC) - timedelta(days=days)
        events = db.session.scalars(
            scoped(Event, company_id)
            .where(
                Event.occurred_at >= since,
                Event.type.in_([*LINES, *(each for each in SAMPLE_LINES if each != MONEY)]),
            )
            .order_by(Event.occurred_at.desc(), Event.seq.desc())
            .limit(MOST_SAMPLE_LINES)
        ).all()
        for event in reversed(events):
            with db.session.begin_nested():
                if event.type in SAMPLE_LINES:
                    line = post_line(
                        company_id,
                        _sample_room(company_id, event.type),
                        SAMPLE_LINES[event.type],
                        owner_only=True,
                        dedupe_key=f"sample:{event.id}",
                        details={"event": event.type},
                        at=event.occurred_at,
                    )
                    added += line is not None
                else:
                    from_event(event)
        if not added:
            added += _money_lines(company_id)
    return added


def _money_lines(company_id: uuid.UUID) -> int:
    """A business without stock or jobs has only its money: a few lines say so, so that its
    chat is not empty. Only when nothing else was written. The last five, also when they are
    older than the days asked for: on some days a sample has no money of the last week."""
    events = db.session.scalars(
        scoped(Event, company_id)
        .where(Event.type == MONEY)
        .order_by(Event.occurred_at.desc(), Event.seq.desc())
        .limit(5)
    ).all()
    added = 0
    for event in reversed(events):
        with db.session.begin_nested():
            line = post_line(
                company_id,
                _sample_room(company_id, "cw.invoice_saved"),
                SAMPLE_LINES[MONEY],
                owner_only=True,
                dedupe_key=f"sample:{event.id}",
                details={"event": event.type},
                at=event.occurred_at,
            )
            added += line is not None
    return added


def from_event(event) -> None:
    """One saved event gives at most one line. Nothing is written without a record behind it."""
    company_id = event.company_id
    payload = event.payload or {}
    if event.type == "approval.requested":
        _approval_line(company_id, payload)
        return
    if event.type not in LINES or "task_id" not in payload:
        return
    task = db.session.scalar(
        scoped(Task, company_id).where(Task.id == uuid.UUID(payload["task_id"]))
    )
    if task is None or task.assignee_id is None:
        return
    member = db.session.get(Member, task.assignee_id)
    if member is None:
        return
    in_chat = bool(task.input.get("chat_room"))
    if event.type != "work.given" and member.kind != "ai" and not in_chat:
        return
    room = room_for_key(company_id, task.input.get("chat_room"), member)
    text = LINES[event.type].format(name=member.display_name, title=task.title)
    kind = "work" if event.type == "work.given" else "text"
    post_line(
        company_id,
        room,
        text,
        kind=kind,
        by_member_id=member.id if member.kind == "ai" and event.type != "work.given" else None,
        task_id=task.id,
        owner_only=not in_chat,
        dedupe_key=f"given:{task.id}" if kind == "work" else f"{event.type}:{event.id}",
        details={"event": event.type},
    )


def _approval_line(company_id: uuid.UUID, payload: dict) -> None:
    from app.models.control import Approval

    if "approval_id" not in payload:
        return
    approval = db.session.scalar(
        scoped(Approval, company_id).where(Approval.id == uuid.UUID(payload["approval_id"]))
    )
    if approval is None:
        return
    member = db.session.get(Member, approval.requested_by_id)
    task = db.session.get(Task, approval.task_id)
    room = room_for_key(company_id, task.input.get("chat_room") if task else None, member)
    # Amounts are for the owner only (D109): the card says only that something waits
    post_line(
        company_id,
        room,
        f"{member.display_name} asks you to look at something.",
        kind="card",
        by_member_id=member.id,
        task_id=approval.task_id,
        approval_id=approval.id,
        owner_only=True,
        dedupe_key=f"approval:{approval.id}",
    )
