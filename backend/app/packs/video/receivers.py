"""Where the Video editor's work goes (S38-06): the doubts of a video order.

The editor reads the numbered phrases and the brief and chooses doubts from a list. Code finds
the doubts that can be measured and writes every question from data; the model's picks are only
kinds and phrase numbers (D31, D122)."""

from __future__ import annotations

import uuid
from typing import Any

from app.core.history import Actor
from app.core.task_kinds import TaskContext
from app.engine.tools.receivers import Receiver
from app.packs.video import finding

DOUBTS = "video.doubts"
# The words of the brief that the editor reads, in order
BRIEF_KEYS = ("kind", "length", "pace", "must_keep", "must_cut", "captions", "voice", "music")


def _enquiry_id(context: TaskContext) -> uuid.UUID:
    return uuid.UUID(str(context.input["enquiry_id"]))


def _actor(context: TaskContext) -> Actor:
    return Actor(kind="member", id=str(context.member_id))


def brief_words(material: finding.Material) -> str:
    said = []
    for key in BRIEF_KEYS:
        value = material.value(key)
        if value not in (None, "", []):
            text = ", ".join(value) if isinstance(value, list) else str(value)
            said.append(f"{key.replace('_', ' ')}: {text.replace('_', ' ')}")
    return "; ".join(said)


def _gather(context: TaskContext, settings: Any) -> dict[str, Any] | None:
    material = finding.material_of(context.company_id, _enquiry_id(context))
    things = [
        {
            "id": each.id,
            # Private text never goes to a model (S37-07): it is already marked
            "text": "(hidden)" if each.marks.get("private") else each.text,
        }
        for each in material.phrases
    ]
    return {"things": things, "about": brief_words(material)}


def _keep(context: TaskContext, settings: Any, result: dict[str, Any]) -> dict[str, Any]:
    enquiry_id = _enquiry_id(context)
    material = finding.material_of(context.company_id, enquiry_id)
    by_code = finding.find_code_doubts(material)
    by_editor = finding.found_from_picks(material, result.get("picks", []))
    made = finding.write_doubts(
        context.company_id, enquiry_id, [*by_code, *by_editor], actor=_actor(context)
    )
    return {"doubts_written": len(made), "doubts": [each.key for each in made]}


def _stopped(context: TaskContext, settings: Any, why: str) -> None:
    """The editor could not read: the doubts that code can find are written all the same."""
    enquiry_id = _enquiry_id(context)
    material = finding.material_of(context.company_id, enquiry_id)
    finding.write_doubts(
        context.company_id, enquiry_id, finding.find_code_doubts(material), actor=_actor(context)
    )


RECEIVER = Receiver(DOUBTS, _gather, _keep, _stopped)

# --- The client's answer, read into the doubts (S38-07) --------------------------------------

ANSWER = "video.doubts_answer"
LONGEST_LABEL = 190


def _answer_enquiry(context: TaskContext) -> uuid.UUID:
    return uuid.UUID(str(context.input["event"]["enquiry_id"]))


def doubts_form(doubts: list[Any]) -> dict[str, Any]:
    """The open doubts as a form: one choice field for each, so that the form reader fills them."""
    from app.engine.abilities.forms import Form

    fields = []
    for number, doubt in enumerate(doubts, 1):
        options = [each["key"] for each in doubt.choices]
        said = "; ".join(
            f"{letter}) {each['label']}"
            for letter, each in zip("abcdefgh", doubt.choices, strict=False)
        )
        fields.append(
            {
                "key": f"q{number}",
                "label": f"{number}. {doubt.question}"[:LONGEST_LABEL],
                "kind": "choice",
                "options": options,
                "hint": f"The client may write the letter: {said}"[:200],
            }
        )
    form = Form.model_validate(
        {
            "key": "doubts",
            "title": "Doubts",
            "about": "The client answers questions about their video, by number and letter.",
            "words": "",
            "fields": fields,
        }
    )
    return form.model_dump(mode="json", exclude_none=True)


def _open_doubts(company_id: uuid.UUID, enquiry_id: uuid.UUID) -> list[Any]:
    from app.packs.video import doubting

    return [each for each in doubting.doubts_of(company_id, enquiry_id) if each.state == "asked"]


def _gather_answer(context: TaskContext, settings: Any) -> dict[str, Any] | None:
    from app.packs.video import doubting

    enquiry_id = _answer_enquiry(context)
    sent = [
        each
        for each in doubting.messages_of(context.company_id, enquiry_id)
        if each.kind == "ask" and each.sent_on is not None and each.answer_text
    ]
    open_ones = _open_doubts(context.company_id, enquiry_id)
    if not sent or not open_ones:
        return None
    return {
        "form": doubts_form(open_ones),
        "texts": [{"by": "client", "text": sent[-1].answer_text}],
    }


def _keep_answer(context: TaskContext, settings: Any, result: dict[str, Any]) -> dict[str, Any]:
    """What was found is only proposed. The owner presses "Use these answers" (D81)."""
    from app.core.history import audit
    from app.core.transaction import transaction
    from app.extensions import db

    enquiry_id = _answer_enquiry(context)
    with transaction():
        open_ones = _open_doubts(context.company_id, enquiry_id)
        found = 0
        for number, doubt in enumerate(open_ones, 1):
            value = (result.get("values") or {}).get(f"q{number}")
            if value is not None and value["value"] in {each["key"] for each in doubt.choices}:
                doubt.proposed = value["value"]
                doubt.detail = {**doubt.detail, "words": value["words"]}
                found += 1
        db.session.flush()
        audit(
            context.company_id,
            "video.doubts_answer_read",
            actor=_actor(context),
            target_type="enquiry",
            target_id=enquiry_id,
            details={"found": found, "open": len(open_ones)},
        )
    return {"proposed": found, "open": len(open_ones)}


ANSWER_RECEIVER = Receiver(ANSWER, _gather_answer, _keep_answer)


# --- The cut: the parts that stay, the plan, the titles (S39-03) -------------------------------

CUT = "video.cut"
PLAN = "video.plan"
TITLES = "video.titles"


def _enquiry_of(context: TaskContext) -> uuid.UUID:
    """The order: a workflow gives ``enquiry_id``, an event gives it in its payload."""
    if "enquiry_id" in context.input:
        return uuid.UUID(str(context.input["enquiry_id"]))
    return uuid.UUID(str(context.input["event"]["enquiry_id"]))


def _gather_cut(context: TaskContext, settings: Any) -> dict[str, Any] | None:
    from app.core.task_kinds import NeedsHelp
    from app.packs.video import cutting

    given = cutting.given_for(context.company_id, _enquiry_of(context))
    if given is None:
        raise NeedsHelp("The words of the main talk are not ready, so nothing can be chosen.")
    return given


def _keep_cut(context: TaskContext, settings: Any, result: dict[str, Any]) -> dict[str, Any]:
    from app.core.task_kinds import NeedsHelp
    from app.packs.video import cutting

    if result.get("problems"):
        raise NeedsHelp("The choice of parts was not right: " + " ".join(result["problems"][:3]))
    cut = cutting.keep_choice(
        context.company_id, _enquiry_of(context), result, actor=_actor(context)
    )
    return {"cut_id": str(cut.id), "round": cut.round}


CUT_RECEIVER = Receiver(CUT, _gather_cut, _keep_cut)


def _gather_plan(context: TaskContext, settings: Any) -> dict[str, Any] | None:
    from app.packs.video import cutting

    cut = cutting.latest_cut(context.company_id, _enquiry_of(context))
    if cut is None or cut.state != "planned" or (cut.plan or {}).get("text"):
        return None
    return {"facts": cutting.plan_facts(cut), "language": "en"}


def _keep_plan(context: TaskContext, settings: Any, result: dict[str, Any]) -> dict[str, Any]:
    from app.packs.video import cutting

    cut = cutting.keep_plan(
        context.company_id, _enquiry_of(context), result["text"], actor=_actor(context)
    )
    return {"cut_id": str(cut.id)} if cut else {}


PLAN_RECEIVER = Receiver(PLAN, _gather_plan, _keep_plan)


def _gather_titles(context: TaskContext, settings: Any) -> dict[str, Any] | None:
    from app.packs.video import cutting

    enquiry_id = _enquiry_of(context)
    cut = cutting.latest_cut(context.company_id, enquiry_id)
    if cut is None or cut.state not in ("cut", "rendered", "checked", "final"):
        return None
    told = bool((cut.choice or {}).get("lines"))
    phrases = [] if told else cutting.phrases_of_main(context.company_id, enquiry_id)
    return {"facts": cutting.titles_facts(cut, phrases), "language": "en"}


def _keep_titles(context: TaskContext, settings: Any, result: dict[str, Any]) -> dict[str, Any]:
    from app.packs.video import cutting

    cut = cutting.keep_titles(
        context.company_id, _enquiry_of(context), result["text"], actor=_actor(context)
    )
    return {"cut_id": str(cut.id)} if cut else {}


TITLES_RECEIVER = Receiver(TITLES, _gather_titles, _keep_titles)


# --- A comment pasted from the client's message (S40-04) -------------------------------------

NOTE = "video.pasted_note"
# What a pasted comment is not a change: the sort says it, and no note is made
NOT_A_CHANGE = ("ok", "question")


def _pasted(context: TaskContext) -> dict[str, Any]:
    return context.input["event"]


def _gather_note(context: TaskContext, settings: Any) -> dict[str, Any] | None:
    from app.services.records.contacts import without_people

    text = str(_pasted(context).get("text") or "")
    if not text.strip():
        return None
    return {
        "text": without_people(context.company_id, text),
        "about": "one comment of the client about the first cut of their video",
    }


def _keep_note(context: TaskContext, settings: Any, result: dict[str, Any]) -> dict[str, Any]:
    from app.extensions import db
    from app.packs.video import pasting, reviewing
    from app.packs.video.models import NOTE_KINDS, VideoCut

    event = _pasted(context)
    review = reviewing.get_review(context.company_id, uuid.UUID(str(event["review_id"])))
    sort = result["sort"]
    if sort in NOT_A_CHANGE:
        return {"sort": sort, "headline": f"A comment that is {sort}: no change was made."}
    if review.state == "approved":
        return {"sort": sort, "headline": "The review is closed: the comment was not added."}
    cut = db.session.get_one(VideoCut, review.cut_id)
    at = event.get("at_second")
    # "not sure" and a heading wish stay as "other": a person types the new words
    kind = sort if sort in NOTE_KINDS and sort != "heading" else "other"
    text = str(event.get("text") or "")
    reviewing.add_note(
        context.company_id,
        review.id,
        section=pasting.section_at(reviewing.sections_of(cut), at),
        at_second=at,
        kind=kind,
        text=text,
        by="client",
        source="pasted",
        actor=_actor(context),
    )
    return {"sort": sort, "headline": f"A pasted comment was added as {kind.replace('_', ' ')}."}


NOTE_RECEIVER = Receiver(NOTE, _gather_note, _keep_note)


# --- The moments of a talk, for short clips (S41-03) -----------------------------------------

MOMENTS = "video.moments"


def _gather_moments(context: TaskContext, settings: Any) -> dict[str, Any] | None:
    from app.core.task_kinds import NeedsHelp
    from app.packs.video import clipping

    given = clipping.given_for_moments(context.company_id, _enquiry_of(context))
    if given is None:
        raise NeedsHelp("The words of the main talk are not ready, so nothing can be chosen.")
    if given["fixed"] and given["count"] == 0:
        # Round 2 where no short changes (only words or headings): code puts them all back
        clipping.keep_moments(
            context.company_id,
            _enquiry_of(context),
            {"moments": [], "fewer_because": ""},
            actor=_actor(context),
        )
        return None
    return given


def _keep_moments(context: TaskContext, settings: Any, result: dict[str, Any]) -> dict[str, Any]:
    from app.core.task_kinds import NeedsHelp
    from app.packs.video import clipping

    if result.get("problems"):
        raise NeedsHelp("The moments were not right: " + " ".join(result["problems"][:3]))
    cut = clipping.keep_moments(
        context.company_id, _enquiry_of(context), result, actor=_actor(context)
    )
    return {"cut_id": str(cut.id), "round": cut.round, "moments": len(result["moments"])}


MOMENTS_RECEIVER = Receiver(MOMENTS, _gather_moments, _keep_moments)


# --- The chapters and the show notes of a talk (S42-08) ---------------------------------------

CHAPTERS = "video.chapters"
NOTES = "video.notes"


def _gather_chapters(context: TaskContext, settings: Any) -> dict[str, Any] | None:
    from app.core.task_kinds import NeedsHelp
    from app.packs.video import talks

    given = talks.given_for_chapters(context.company_id, _enquiry_of(context))
    if given is None:
        raise NeedsHelp("The words of the main talk are not ready, so nothing can be chosen.")
    return given


def _keep_chapters(context: TaskContext, settings: Any, result: dict[str, Any]) -> dict[str, Any]:
    from app.core.task_kinds import NeedsHelp
    from app.packs.video import talks

    if result.get("problems"):
        raise NeedsHelp("The chapters were not right: " + " ".join(result["problems"][:3]))
    cut = talks.keep_chapters(
        context.company_id, _enquiry_of(context), result, actor=_actor(context)
    )
    return {
        "cut_id": str(cut.id),
        "round": cut.round,
        "sections": len(result["sections"]),
    }


CHAPTERS_RECEIVER = Receiver(CHAPTERS, _gather_chapters, _keep_chapters)


def _gather_notes(context: TaskContext, settings: Any) -> dict[str, Any] | None:
    from app.packs.video import cutting, talks

    cut = cutting.latest_cut(context.company_id, _enquiry_of(context))
    if cut is None or (cut.titles or {}).get("notes"):
        return None
    facts = talks.notes_facts(context.company_id, _enquiry_of(context))
    return {"facts": facts, "language": "en"} if facts else None


def _keep_notes(context: TaskContext, settings: Any, result: dict[str, Any]) -> dict[str, Any]:
    from app.packs.video import talks

    cut = talks.keep_notes(
        context.company_id, _enquiry_of(context), result["text"], actor=_actor(context)
    )
    return {"cut_id": str(cut.id)} if cut else {}


NOTES_RECEIVER = Receiver(NOTES, _gather_notes, _keep_notes)
