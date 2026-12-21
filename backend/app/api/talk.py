"""The window of the owner: asking the head of the company (S10-02, S10-07, S10-09).

Only the owner, and only their own talk. Nothing is started or approved by what is written
here: an answer only offers buttons, and they use the routes that start work anyway.
"""

from flask import Blueprint, g, request
from flask_security import auth_required, current_user
from spectree import Response

from app.api.schemas import (
    ErrorOut,
    NoteIn,
    NoteListOut,
    NoteOut,
    ReadyIn,
    TalkAnsweringOut,
    TalkForgottenOut,
    TalkHeadOut,
    TalkIn,
    TalkListIn,
    TalkMessageOut,
    TalkOut,
    TalkToldIn,
)
from app.api.spec import spec
from app.api.writing import _out as written_out
from app.core.history import Actor
from app.core.scope import company_access
from app.core.sentences import ready_questions
from app.core.transaction import transaction
from app.services.company.companies import get_company
from app.services.talk import talk
from app.services.work import ready_answers

bp = Blueprint("talk", __name__)
BASE = "/companies/<uuid:company_id>/talk"
TAGS = ["Talk"]


def _actor() -> Actor:
    return Actor.for_user(current_user)


def _message(found, states=None) -> TalkMessageOut:
    details = found.details or {}
    saved, added = states or talk.card_states(found.company_id, [found])
    card = details.get("card")
    if card:
        rows = saved.get(card.get("group_id"), [])
        card = {**card, "saved": [written_out(row).model_dump(mode="json") for row in rows]}
    people_card = details.get("people_card")
    if people_card:
        members = added.get(people_card.get("group_id"), [])
        people_card = {
            **people_card,
            "added": [{"id": str(each.id), "name": each.display_name} for each in members],
        }
    team_card = details.get("team_card")
    if team_card:
        members = added.get(team_card.get("group_id"), [])
        team_card = {
            **team_card,
            "added": [{"id": str(each.id), "name": each.display_name} for each in members],
        }
    return TalkMessageOut(
        id=found.id,
        seq=found.seq,
        by=found.by,
        text=found.text,
        at=found.created_at,
        looked_at=details.get("looked_at", []),
        sources=details.get("sources", []),
        offers=details.get("offers", []),
        unknown=details.get("unknown", ""),
        remember=details.get("remember"),
        words_by=details.get("words_by"),
        language=details.get("language"),
        card=card,
        people_card=people_card,
        team_card=team_card,
        card_dropped=bool(details.get("card_dropped")),
    )


@bp.get(BASE)
@auth_required()
@company_access(role="owner")
@spec.validate(
    query=TalkListIn,
    resp=Response(HTTP_200=TalkOut, HTTP_403=ErrorOut, HTTP_404=ErrorOut),
    tags=TAGS,
)
def read_talk(company_id):
    """The last messages, and whether an answer is on the way."""
    query: TalkListIn = request.context.query
    found = talk.read(
        g.company_id, current_user.id, before_seq=query.before, member_id=query.member_id
    )
    head = found.head
    answering = found.answering
    return TalkOut(
        head=TalkHeadOut(member_id=head.id, name=head.display_name, title=head.title)
        if head
        else None,
        contacts=[
            TalkHeadOut(member_id=each.id, name=each.display_name, title=each.title)
            for each in talk.contacts(g.company_id)
        ],
        messages=[
            _message(each, states)
            for states in [talk.card_states(g.company_id, found.messages)]
            for each in found.messages
        ],
        more=found.more,
        answering=TalkAnsweringOut(task_id=answering.task_id, looked_at=answering.looked_at)
        if answering
        else None,
        can_ask=found.why_not is None,
        why_not=found.why_not,
        ready=[
            {"key": key, "text": ready_questions()[key]}
            for key in ready_answers.questions_of(get_company(g.company_id))
            if key in ready_questions()
        ],
    )


@bp.post(BASE)
@auth_required()
@company_access(role="owner")
@spec.validate(
    json=TalkIn,
    resp=Response(HTTP_202=TalkMessageOut, HTTP_403=ErrorOut, HTTP_409=ErrorOut),
    tags=TAGS,
)
def say(company_id):
    """Ask something. The answer comes later; the stream says when."""
    body: TalkIn = request.context.json
    message, _ = talk.say(
        g.company_id,
        current_user.id,
        body.text,
        str(body.request_id),
        actor=_actor(),
        member_id=body.member_id,
    )
    return _message(message), 202


@bp.post(f"{BASE}/messages/<uuid:message_id>/drop-card")
@auth_required()
@company_access(role="owner")
@spec.validate(
    resp=Response(HTTP_200=TalkMessageOut, HTTP_403=ErrorOut, HTTP_404=ErrorOut),
    tags=TAGS,
)
def drop_card(company_id, message_id):
    """The owner says a card is not right. Nothing was saved, and the card stays away."""
    message = talk.drop_card(g.company_id, current_user.id, message_id, actor=_actor())
    return _message(message)


@bp.post(f"{BASE}/ready")
@auth_required()
@company_access(role="owner")
@spec.validate(
    json=ReadyIn,
    resp=Response(HTTP_200=TalkMessageOut, HTTP_403=ErrorOut, HTTP_404=ErrorOut),
    tags=TAGS,
)
def ask_ready(company_id):
    """One of the four ready questions: answered at once, without any model."""
    body: ReadyIn = request.context.json
    company = get_company(g.company_id)
    found = ready_answers.answer(company, body.key, body.language)
    details = {
        "looked_at": [],
        "sources": [{"label": s.label, "to": s.to} for s in found.sources],
        "offers": [],
        "unknown": "",
        "words_by": "code",
        "language": body.language,
    }
    question = ready_questions(body.language)[body.key]
    return _message(
        talk.ask_ready(
            g.company_id,
            current_user.id,
            question,
            "\n".join(found.lines),
            details,
            str(body.request_id),
            actor=_actor(),
            member_id=body.member_id,
        )
    )


@bp.post(f"{BASE}/tell-head")
@auth_required()
@company_access(role="owner")
@spec.validate(
    json=TalkToldIn,
    resp=Response(HTTP_201=TalkMessageOut, HTTP_403=ErrorOut, HTTP_404=ErrorOut, HTTP_409=ErrorOut),
    tags=TAGS,
)
def tell_head(company_id):
    """Pass one line of this talk to the head, word for word. Nothing is decided by it."""
    body: TalkToldIn = request.context.json
    told = talk.tell_head(g.company_id, current_user.id, body.message_id, actor=_actor())
    return _message(told), 201


@bp.delete(BASE)
@auth_required()
@company_access(role="owner")
@spec.validate(
    resp=Response(HTTP_200=TalkForgottenOut, HTTP_403=ErrorOut, HTTP_409=ErrorOut), tags=TAGS
)
def forget(company_id):
    """Really delete the talk, also the copies the calls to the model kept."""
    return TalkForgottenOut(deleted=talk.forget(g.company_id, current_user.id, actor=_actor()))


@bp.get(f"{BASE}/notes")
@auth_required()
@company_access(role="owner")
@spec.validate(resp=Response(HTTP_200=NoteListOut, HTTP_403=ErrorOut), tags=TAGS)
def list_notes(company_id):
    return NoteListOut(
        notes=[
            NoteOut(id=note.id, text=note.text, at=note.created_at)
            for note in talk.notes(g.company_id, current_user.id)
        ]
    )


@bp.post(f"{BASE}/notes")
@auth_required()
@company_access(role="owner")
@spec.validate(
    json=NoteIn,
    resp=Response(HTTP_201=NoteOut, HTTP_403=ErrorOut, HTTP_409=ErrorOut),
    tags=TAGS,
)
def add_note(company_id):
    body: NoteIn = request.context.json
    with transaction():
        note = talk.add_note(g.company_id, current_user.id, body.text, actor=_actor())
    return NoteOut(id=note.id, text=note.text, at=note.created_at), 201


@bp.delete(f"{BASE}/notes/<uuid:note_id>")
@auth_required()
@company_access(role="owner")
@spec.validate(resp=Response(HTTP_204=None, HTTP_403=ErrorOut, HTTP_404=ErrorOut), tags=TAGS)
def delete_note(company_id, note_id):
    talk.delete_note(g.company_id, current_user.id, note_id, actor=_actor())
    return "", 204
