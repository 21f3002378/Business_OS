"""The cut of a video order: what stays, the plan, the owner's OK, the edit list (S39-03).

The model only chooses parts and writes sentences (through ``ab.pick_parts`` and ``ab.write``).
Code reads the brief and the doubts' answers into rules, checks the choice, sums the lengths,
turns the approved choice into times, and moves the cut from one state to the next. Nothing is
approved by a sentence (D81): the owner presses Approve."""

from __future__ import annotations

import uuid
from typing import Any

from app.core.errors import AppError, ValidationFailedError
from app.core.history import Actor, audit, emit_event
from app.core.scope import scoped
from app.core.transaction import transaction
from app.engine.tools.media import edit_list, store, transcribe
from app.engine.tools.media.phrases import Phrase, phrase_list
from app.extensions import db
from app.packs.video import finding
from app.packs.video.doubting import doubts_of
from app.packs.video.doubts import length_range
from app.packs.video.models import VideoCut

CHOSEN = "video.cut_chosen"
PLAN_READY = "video.plan_ready"
PLAN_APPROVED = "video.plan_approved"
PLAN_CHANGED = "video.plan_changed"
CUT_BUILT = "video.cut_built"
TITLES_READY = "video.titles_ready"
FINAL_PRESSED = "video.final_pressed"
LONGEST_CHANGE = 600
LONG_PAUSE_MARK = 1.0
# The brief's words that the editor reads to choose parts
BRIEF_KEYS = ("kind", "pace", "must_keep", "must_cut", "remove_mistakes", "captions", "music")
# What the cut reasons are called in the plan
REASON_WORDS = {
    "mistake": "mistakes",
    "retake": "repeated takes",
    "pause": "long pauses",
    "off_topic": "off-topic parts",
    "private": "private details",
    "filler": "fillers",
    "asked_to_cut": "parts you asked us to cut",
    "too_long": "parts cut to fit the length",
}


def kind_key(company_id: uuid.UUID, enquiry_id: uuid.UUID) -> str:
    """The kind of video of an order. It goes in the events, so that each post hears only its own
    kind (a clips order never starts the talking-head editor)."""
    from app.packs.client_work.orders import order_of
    from app.packs.video.brief import kind_of

    order = order_of(company_id, enquiry_id)
    found = kind_of(order.details if order else {})
    # An order that names no kind was always the talking-head editor's work
    return "talking_head" if found == "unknown" else found


def event_payload(company_id: uuid.UUID, enquiry_id: uuid.UUID, cut: VideoCut) -> dict[str, str]:
    return {
        "enquiry_id": str(enquiry_id),
        "cut_id": str(cut.id),
        "kind": kind_key(company_id, enquiry_id),
    }


def cuts_of(company_id: uuid.UUID, enquiry_id: uuid.UUID) -> list[VideoCut]:
    return list(
        db.session.scalars(
            scoped(VideoCut, company_id)
            .where(VideoCut.enquiry_id == enquiry_id)
            .order_by(VideoCut.round, VideoCut.version, VideoCut.seq)
        )
    )


def latest_cut(company_id: uuid.UUID, enquiry_id: uuid.UUID) -> VideoCut | None:
    found = cuts_of(company_id, enquiry_id)
    return found[-1] if found else None


def get_cut(company_id: uuid.UUID, cut_id: uuid.UUID) -> VideoCut:
    cut = db.session.scalar(scoped(VideoCut, company_id).where(VideoCut.id == cut_id))
    if cut is None:
        raise AppError("This cut was not found.", code="not_found", status=404)
    return cut


def _target_seconds(material: finding.Material) -> int | None:
    """The target length: the middle of the range of the length that the client chose."""
    found = length_range(material.value("length"))
    return round((found[0] + found[1]) / 2) if found else None


def _marks_of(phrase: Phrase) -> list[str]:
    marks = []
    if phrase.marks.get("private"):
        marks.append("private")
    if "repeat_of" in phrase.marks:
        marks.append(f"repeat of {phrase.marks['repeat_of']}")
    if "filler" in phrase.marks:
        marks.append("filler")
    if "unsure" in phrase.marks:
        marks.append("unsure")
    if phrase.pause_before and phrase.pause_before >= LONG_PAUSE_MARK:
        marks.append(f"pause before {phrase.pause_before:g}s")
    return marks


def rules_from_doubts(
    company_id: uuid.UUID, enquiry_id: uuid.UUID
) -> tuple[list[str], dict[str, list[str]]]:
    """What the client's answers say, as sentences for the editor and as ids for code."""
    said: list[str] = []
    ids: dict[str, list[str]] = {"must_keep": [], "must_cut": [], "keep_private": []}
    for doubt in doubts_of(company_id, enquiry_id):
        if doubt.state != "answered" or not doubt.answer:
            continue
        label = next((c["label"] for c in doubt.choices if c["key"] == doubt.answer), doubt.answer)
        said.append(f"{doubt.question} Answer: {label}.")
        if doubt.key == "private" and doubt.answer == "keep":
            ids["keep_private"] += doubt.about
        elif doubt.key == "private":
            ids["must_cut"] += doubt.about
        elif doubt.key == "off_topic":
            ids["must_cut" if doubt.answer == "cut" else "must_keep"] += doubt.about
    return said, ids


def given_for(company_id: uuid.UUID, enquiry_id: uuid.UUID) -> dict[str, Any] | None:
    """What ``ab.pick_parts`` reads: the numbered parts of the main talk, the brief, the answers."""
    material = finding.material_of(company_id, enquiry_id)
    main = finding.main_file(material.files)
    phrases = material.by_file.get(str(main.id), []) if main else []
    if not phrases:
        return None
    parts = [
        {
            "id": each.id,
            "seconds": round(each.end - each.start, 2),
            # Private text never goes to a model (S37-07)
            "text": "(hidden)" if each.marks.get("private") else each.text,
            "marks": _marks_of(each),
        }
        for each in phrases
    ]
    brief = {
        key: ", ".join(value) if isinstance(value, list) else str(value)
        for key in BRIEF_KEYS
        if (value := material.value(key)) not in (None, "", [])
    }
    said, ids = rules_from_doubts(company_id, enquiry_id)
    from app.packs.video import reviewing

    asked = reviewing.rules_for_next_round(company_id, enquiry_id)
    ids["must_cut"] = [*ids["must_cut"], *asked.get("must_cut", [])]
    ids["must_keep"] = [*ids["must_keep"], *asked.get("must_keep", [])]
    said += [f"The client asked for this change: {each}" for each in asked.get("sentences", [])]
    last = latest_cut(company_id, enquiry_id)
    change = (last.plan or {}).get("change") if last else None
    if change:
        said.append(f"The owner asked for this change to the plan: {change}")
    return {
        "parts": parts,
        "brief": brief,
        "answers": said,
        "target_seconds": _target_seconds(material),
        **ids,
    }


def keep_choice(
    company_id: uuid.UUID, enquiry_id: uuid.UUID, result: dict[str, Any], *, actor: Actor
) -> VideoCut:
    """Write the chosen parts as a new round of the cut. The plan comes next."""
    last = latest_cut(company_id, enquiry_id)
    given = given_for(company_id, enquiry_id) or {}
    from app.packs.video import reviewing

    headings = reviewing.rules_for_next_round(company_id, enquiry_id).get("headings", {})
    chosen = {key: result[key] for key in ("keep", "cut", "sections", "seconds")}
    chosen = reviewing.apply_headings(chosen, headings)
    with transaction():
        cut = VideoCut(
            company_id=company_id,
            enquiry_id=enquiry_id,
            round=(last.round + 1) if last else 1,
            version=1,
            state="planned",
            choice=chosen,
            plan={"target_seconds": given.get("target_seconds")},
            data_origin="entered",
        )
        db.session.add(cut)
        db.session.flush()
        audit(
            company_id,
            CHOSEN,
            actor=actor,
            target_type="enquiry",
            target_id=enquiry_id,
            details={"cut_id": str(cut.id), "round": cut.round, "kept": len(result["keep"])},
        )
        emit_event(company_id, CHOSEN, event_payload(company_id, enquiry_id, cut))
    return cut


def plan_facts(cut: VideoCut) -> dict[str, str]:
    """The facts the plan is written from: only what code counted or the model chose."""
    cuts: dict[str, int] = {}
    for reason in cut.choice["cut"].values():
        cuts[reason] = cuts.get(reason, 0) + 1
    gone = ", ".join(f"{count} {REASON_WORDS.get(key, key)}" for key, count in cuts.items())
    seconds = round(float(cut.choice["seconds"]))
    minutes, rest = divmod(seconds, 60)
    length = f"about {minutes} min {rest} s" if minutes else f"about {rest} s"
    facts = {
        "sections": "; ".join(each["title"] for each in cut.choice["sections"]),
        "length": length,
        "what_stays": f"{len(cut.choice['keep'])} parts of the talk, in the order they were said",
        "what_goes": gone or "nothing",
    }
    change = cut.plan.get("change")
    if change:
        facts["your_change"] = str(change)
    return facts


def keep_plan(
    company_id: uuid.UUID, enquiry_id: uuid.UUID, text: str, *, actor: Actor
) -> VideoCut | None:
    cut = latest_cut(company_id, enquiry_id)
    if cut is None or cut.state != "planned":
        return None
    with transaction():
        cut.plan = {**cut.plan, "text": text}
        audit(
            company_id,
            PLAN_READY,
            actor=actor,
            target_type="enquiry",
            target_id=enquiry_id,
            details={"cut_id": str(cut.id)},
        )
        emit_event(company_id, PLAN_READY, {"enquiry_id": str(enquiry_id), "cut_id": str(cut.id)})
    return cut


def approve_plan(company_id: uuid.UUID, enquiry_id: uuid.UUID, *, actor: Actor) -> VideoCut:
    """The owner presses Approve (D81, D103): only then the cut may be made."""
    cut = latest_cut(company_id, enquiry_id)
    if cut is None or cut.state != "planned" or not (cut.plan or {}).get("text"):
        raise AppError("There is no plan to approve yet.", code="no_plan", status=409)
    with transaction():
        cut.state = "approved"
        audit(
            company_id,
            PLAN_APPROVED,
            actor=actor,
            target_type="enquiry",
            target_id=enquiry_id,
            details={"cut_id": str(cut.id)},
        )
        emit_event(
            company_id, PLAN_APPROVED, {"enquiry_id": str(enquiry_id), "cut_id": str(cut.id)}
        )
    return cut


def change_plan(
    company_id: uuid.UUID, enquiry_id: uuid.UUID, text: str, *, actor: Actor
) -> VideoCut:
    """One sentence from the owner: the editor plans again with it. It approves nothing."""
    words = " ".join(text.split())
    if not words:
        raise ValidationFailedError("Write what you want changed.")
    if len(words) > LONGEST_CHANGE:
        raise ValidationFailedError(f"Write it in at most {LONGEST_CHANGE} letters.")
    cut = latest_cut(company_id, enquiry_id)
    if cut is None or cut.state != "planned" or not (cut.plan or {}).get("text"):
        raise AppError("There is no plan to change yet.", code="no_plan", status=409)
    with transaction():
        cut.plan = {**cut.plan, "change": words}
        audit(
            company_id,
            PLAN_CHANGED,
            actor=actor,
            target_type="enquiry",
            target_id=enquiry_id,
            details={"cut_id": str(cut.id)},
        )
        emit_event(company_id, PLAN_CHANGED, event_payload(company_id, enquiry_id, cut))
    return cut


def _brief_value(details: dict[str, Any], key: str) -> Any:
    return (details.get(key) or {}).get("value")


def press_final(
    company_id: uuid.UUID,
    enquiry_id: uuid.UUID,
    *,
    actor: Actor,
    allow_states: tuple[str, ...] = ("checked",),
) -> VideoCut:
    """The press that lets the full-size render begin. Twice counts once."""
    cut = latest_cut(company_id, enquiry_id)
    if cut is None or cut.state not in allow_states:
        raise AppError("The cut is not checked yet.", code="not_checked", status=409)
    if (cut.plan or {}).get("final_pressed"):
        return cut
    with transaction():
        cut.plan = {**cut.plan, "final_pressed": True}
        audit(
            company_id,
            FINAL_PRESSED,
            actor=actor,
            target_type="enquiry",
            target_id=enquiry_id,
            details={"cut_id": str(cut.id)},
        )
        emit_event(
            company_id, FINAL_PRESSED, {"enquiry_id": str(enquiry_id), "cut_id": str(cut.id)}
        )
    return cut


def build_edit_list(company_id: uuid.UUID, enquiry_id: uuid.UUID, *, actor: Actor) -> VideoCut:
    """Code turns the approved choice into times. No model, no ffmpeg."""
    from app.packs.client_work.orders import order_of

    cut = latest_cut(company_id, enquiry_id)
    if cut is None or cut.state != "approved":
        raise AppError("The plan is not approved yet.", code="not_approved", status=409)
    files = store.files_of(company_id, "order", enquiry_id)
    order = order_of(company_id, enquiry_id)
    details = dict(order.details) if order else {}
    from app.packs.video.brief import kind_of
    from app.packs.video.kinds import get_kind

    chosen = get_kind(kind_of(details))
    if chosen is not None and chosen.narration is not None:
        return _keep_edit_list(
            company_id,
            enquiry_id,
            cut,
            _narrated_edit(company_id, enquiry_id, cut, details, files),
            actor,
        )
    main = finding.main_file(files)
    transcript = transcribe.latest(company_id, main) if main else None
    if main is None or transcript is None or not transcript.phrases:
        raise AppError("The words of the main talk are not ready.", code="no_words", status=409)
    captions = str(_brief_value(details, "captions") or "simple")
    music = next((each for each in files if each.role == "music"), None)
    said_pace = str(_brief_value(details, "pace") or "normal")
    pace = said_pace if said_pace in edit_list.PACES else "normal"
    if chosen is not None and chosen.talk is not None:
        from app.packs.video import talks

        built = talks.build_talk_edit(
            company_id=company_id,
            enquiry_id=enquiry_id,
            cut=cut,
            main=main,
            transcript=transcript,
            details=details,
            music=music,
        )
    else:
        built = edit_list.build(
            source=str(main.id),
            words=transcript.words,
            phrases=phrase_list(transcript),
            keep=cut.choice["keep"],
            sections=cut.choice["sections"],
            pace=pace,
            captions="none" if captions in ("none", "no") else "simple",
            burn=captions not in ("none", "no", "srt_only"),
            zoom="some" if _brief_value(details, "zoom_on_cuts") in ("some", True) else "none",
            music={"file_id": str(music.id)} if music else None,
        )
    return _keep_edit_list(company_id, enquiry_id, cut, built, actor)


def _narrated_edit(
    company_id: uuid.UUID,
    enquiry_id: uuid.UUID,
    cut: VideoCut,
    details: dict[str, Any],
    files: list[Any],
) -> dict[str, Any]:
    from app.packs.video import narrated

    music = next((each for each in files if each.role == "music"), None)
    return narrated.build_edit(
        company_id=company_id, enquiry_id=enquiry_id, cut=cut, details=details, music=music
    )


def _keep_edit_list(
    company_id: uuid.UUID,
    enquiry_id: uuid.UUID,
    cut: VideoCut,
    built: dict[str, Any],
    actor: Actor,
) -> VideoCut:
    from app.packs.video import reviewing

    reviewing.apply_corrections(company_id, enquiry_id, built)
    with transaction():
        cut.edit_list = built
        cut.state = "cut"
        audit(
            company_id,
            CUT_BUILT,
            actor=actor,
            target_type="enquiry",
            target_id=enquiry_id,
            details={"cut_id": str(cut.id), "total": built["total"]},
        )
        emit_event(company_id, CUT_BUILT, event_payload(company_id, enquiry_id, cut))
    return cut


def titles_facts(cut: VideoCut, phrases: list[Phrase]) -> dict[str, str]:
    """What the title, the description and the thumbnail texts are written from."""
    if cut.choice.get("lines"):
        # A video told by a narrated voice: written from the script lines
        said = " ".join(each["text"] for each in cut.choice["lines"])
        topic = "; ".join(each["title"] for each in cut.choice.get("sections", []))
        return {
            "topic": topic or cut.choice["lines"][0]["text"],
            "the_talk_starts": " ".join(said.split()[:60]),
            "sections": topic,
        }
    kept = set(cut.choice["keep"])
    said = " ".join(
        each.text for each in phrases if each.id in kept and not each.marks.get("private")
    )
    words = said.split()
    return {
        "topic": "; ".join(each["title"] for each in cut.choice["sections"]),
        "the_talk_starts": " ".join(words[:60]),
        "sections": "; ".join(each["title"] for each in cut.choice["sections"]),
    }


def keep_titles(
    company_id: uuid.UUID, enquiry_id: uuid.UUID, text: str, *, actor: Actor
) -> VideoCut | None:
    """Store the title, the description and the thumbnail texts. Code takes the chapters from the
    sections, never from the text."""
    from app.engine.abilities.lists import get_plan
    from app.engine.abilities.write import layout_of

    cut = latest_cut(company_id, enquiry_id)
    plan = get_plan("video_titles")
    if cut is None or plan is None:
        return None
    lines, _ = layout_of(plan, text)
    from app.packs.video import narrated

    label = narrated.description_label(company_id, cut)
    if label:
        lines["Description"] = (lines.get("Description", "") + "\n" + label).strip()
    sections = (cut.edit_list or {}).get("sections") or []
    with transaction():
        # The thumbnail's frames and picture (S41-09) may be there already: they stay
        kept = {key: value for key, value in (cut.titles or {}).items() if key == "thumbnail"}
        cut.titles = kept | {
            "title": lines.get("Title", ""),
            "description": lines.get("Description", ""),
            "thumbnails": [
                each.strip() for each in lines.get("Thumbnails", "").split("|") if each.strip()
            ],
            "chapters": edit_list.chapters(sections)
            if "start" in (sections[:1] or [{}])[0]
            else [],
        }
        emit_event(company_id, TITLES_READY, {"enquiry_id": str(enquiry_id), "cut_id": str(cut.id)})
    return cut


def phrases_of_main(company_id: uuid.UUID, enquiry_id: uuid.UUID) -> list[Phrase]:
    material = finding.material_of(company_id, enquiry_id)
    main = finding.main_file(material.files)
    return material.by_file.get(str(main.id), []) if main else []
