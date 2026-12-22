"""The client's review of a cut, and the change list for round 2 (S40-01 to S40-06).

The client (or the owner for the client) says, section by section, "Looks good" or "Change
something", with the second and the kind of change. Everything the client writes is data. Code maps
a note to the phrase under its second, makes the change list and applies headings; the owner
presses "Give round 2" and, at the end, "Write down the client's OK" (D81). Nothing is sent by
the app (D103)."""

from __future__ import annotations

import hashlib
import json
import secrets
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

from flask import current_app
from sqlalchemy import select

from app.core.errors import AppError, ValidationFailedError
from app.core.history import Actor, audit, emit_event
from app.core.scope import scoped
from app.core.transaction import transaction
from app.engine.catalog.paths import catalog_file
from app.engine.tools.media import captions_ass
from app.engine.tools.media.phrases import Phrase
from app.extensions import db
from app.packs.video import cutting
from app.packs.video.models import (
    NOTE_KINDS,
    VideoCut,
    VideoReview,
    VideoReviewNote,
)

OPENED = "video.review_opened"
ANSWERED = "video.review_answered"
APPROVED = "video.review_approved"
ROUND_GIVEN = "video.round_given"
OK_WRITTEN = "video.review_done"
LONGEST_TEXT = 600
LONGEST_HEADING = 80
# Kinds whose change is for a person (or Dev), not for the cut
FOR_A_PERSON = ("sound", "picture", "other")
# A section may be looked at once the cut is made and checked
REVIEWABLE = ("rendered", "checked", "final")
# How far from the second a cut phrase may be, to be offered for "keep more"
KEEP_MORE_REACH = 15.0


def _now() -> datetime:
    return datetime.now(UTC)


def reviews_of(company_id: uuid.UUID, enquiry_id: uuid.UUID) -> list[VideoReview]:
    return list(
        db.session.scalars(
            scoped(VideoReview, company_id)
            .where(VideoReview.enquiry_id == enquiry_id)
            .order_by(VideoReview.round, VideoReview.seq)
        )
    )


def latest_review(company_id: uuid.UUID, enquiry_id: uuid.UUID) -> VideoReview | None:
    found = reviews_of(company_id, enquiry_id)
    return found[-1] if found else None


def get_review(company_id: uuid.UUID, review_id: uuid.UUID) -> VideoReview:
    review = db.session.scalar(scoped(VideoReview, company_id).where(VideoReview.id == review_id))
    if review is None:
        raise AppError("This review was not found.", code="not_found", status=404)
    return review


def notes_of(company_id: uuid.UUID, review_id: uuid.UUID) -> list[VideoReviewNote]:
    return list(
        db.session.scalars(
            scoped(VideoReviewNote, company_id)
            .where(VideoReviewNote.review_id == review_id)
            .order_by(VideoReviewNote.seq)
        )
    )


def open_review(company_id: uuid.UUID, enquiry_id: uuid.UUID, *, actor: Actor) -> VideoReview:
    """The review of the newest cut of the order. Opened once for each cut."""
    cut = cutting.latest_cut(company_id, enquiry_id)
    if cut is None or cut.state not in REVIEWABLE:
        raise AppError("The cut is not ready to be looked at.", code="not_ready", status=409)
    found = db.session.scalar(scoped(VideoReview, company_id).where(VideoReview.cut_id == cut.id))
    if found is not None:
        return found
    with transaction():
        review = VideoReview(
            company_id=company_id,
            enquiry_id=enquiry_id,
            cut_id=cut.id,
            round=cut.round,
            state="open",
            data_origin="entered",
        )
        db.session.add(review)
        db.session.flush()
        audit(
            company_id,
            OPENED,
            actor=actor,
            target_type="enquiry",
            target_id=enquiry_id,
            details={"review_id": str(review.id), "round": review.round},
        )
    return review


def sections_of(cut: VideoCut) -> list[dict[str, Any]]:
    built = (cut.edit_list or {}).get("sections") or []
    return [
        {
            "number": number,
            "title": each["title"],
            "start": each.get("start"),
            "end": each.get("end"),
        }
        for number, each in enumerate(built, start=1)
    ]


# --- The link (D191): built, but off until the app is online -----------------------------------


def link_is_on() -> bool:
    return bool(current_app.config.get("VIDEO_REVIEW_LINK_ON"))


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def make_link(company_id: uuid.UUID, review_id: uuid.UUID, *, actor: Actor) -> dict[str, Any]:
    """A new long random token. Only its hash is kept, so the link can be shown only now."""
    if not link_is_on():
        raise AppError(
            "The link for the client is switched off until the app is online. "
            "Open the client view here instead.",
            code="link_off",
            status=409,
        )
    days = int(current_app.config.get("VIDEO_REVIEW_LINK_DAYS", 14))
    token = secrets.token_urlsafe(32)
    with transaction():
        review = get_review(company_id, review_id)
        review.token_hash = token_hash(token)
        review.link_expires_on = _now() + timedelta(days=days)
        audit(
            company_id,
            "video.review_link_made",
            actor=actor,
            target_type="enquiry",
            target_id=review.enquiry_id,
            details={"review_id": str(review.id), "days": days},
        )
    return {"token": token, "expires_on": review.link_expires_on}


def review_by_token(token: str) -> VideoReview:
    """The review that a token opens, or the same plain refusal for every wrong case."""
    refused = AppError("This link does not work.", code="not_found", status=404)
    if not link_is_on() or not token:
        raise refused
    review = db.session.scalar(
        select(VideoReview).where(VideoReview.token_hash == token_hash(token))
    )
    if review is None or review.link_expires_on is None or review.link_expires_on < _now():
        raise refused
    return review


# --- What the client writes -------------------------------------------------------------------


def _checked_section(cut: VideoCut, section: int) -> None:
    if not 1 <= section <= len(sections_of(cut)):
        raise ValidationFailedError("This section is not in the video.")


def _editable(review: VideoReview) -> None:
    if review.state in ("approved",):
        raise AppError("This review is closed.", code="closed", status=409)


def add_note(
    company_id: uuid.UUID,
    review_id: uuid.UUID,
    *,
    section: int,
    at_second: float | None,
    kind: str,
    text: str = "",
    heading_new: str | None = None,
    by: str = "client",
    source: str = "page",
    actor: Actor,
) -> VideoReviewNote:
    """One change. A heading needs the new words; the others may have a short text."""
    if kind not in NOTE_KINDS:
        raise ValidationFailedError("This kind of change is not known.")
    words = " ".join(text.split())[:LONGEST_TEXT]
    heading = " ".join((heading_new or "").split())[:LONGEST_HEADING] or None
    if kind == "heading" and not heading:
        raise ValidationFailedError("Write the new heading.")
    if kind != "heading" and kind != "words_wrong" and not words and at_second is None:
        raise ValidationFailedError("Say where in the video, or write what to change.")
    with transaction():
        review = get_review(company_id, review_id)
        _editable(review)
        cut = db.session.get_one(VideoCut, review.cut_id)
        _checked_section(cut, section)
        if at_second is not None and at_second < 0:
            raise ValidationFailedError("The second cannot be below nothing.")
        note = VideoReviewNote(
            company_id=company_id,
            review_id=review.id,
            section=section,
            at_second=at_second,
            kind=kind,
            text=words,
            heading_new=heading,
            by=by,
            source=source,
            state="new",
            data_origin="entered",
        )
        db.session.add(note)
        # A section with a change is not "good" any more
        review.good_sections = [each for each in review.good_sections if each != section]
        db.session.flush()
    return note


def mark_good(company_id: uuid.UUID, review_id: uuid.UUID, section: int) -> VideoReview:
    with transaction():
        review = get_review(company_id, review_id)
        _editable(review)
        _checked_section(db.session.get_one(VideoCut, review.cut_id), section)
        if section not in review.good_sections:
            review.good_sections = sorted([*review.good_sections, section])
    return review


def remove_note(company_id: uuid.UUID, review_id: uuid.UUID, note_id: uuid.UUID) -> None:
    with transaction():
        review = get_review(company_id, review_id)
        _editable(review)
        note = db.session.scalar(
            scoped(VideoReviewNote, company_id).where(
                VideoReviewNote.id == note_id, VideoReviewNote.review_id == review.id
            )
        )
        if note is None or note.state != "new":
            raise AppError("This change was not found.", code="not_found", status=404)
        note.state = "removed"


def waiting_sections(company_id: uuid.UUID, review: VideoReview) -> list[int]:
    """The sections that are not "Looks good" and have no change yet."""
    cut = db.session.get_one(VideoCut, review.cut_id)
    with_notes = {each.section for each in notes_of(company_id, review.id) if each.state == "new"}
    return [
        each["number"]
        for each in sections_of(cut)
        if each["number"] not in review.good_sections and each["number"] not in with_notes
    ]


def send_changes(company_id: uuid.UUID, review_id: uuid.UUID, *, actor: Actor) -> VideoReview:
    """The client is done with the changes. The owner sees the change list."""
    with transaction():
        review = get_review(company_id, review_id)
        _editable(review)
        if not [each for each in notes_of(company_id, review.id) if each.state == "new"]:
            raise AppError("There are no changes to send.", code="no_changes", status=409)
        review.state, review.answered_on = "answered", _now()
        audit(
            company_id,
            ANSWERED,
            actor=actor,
            target_type="enquiry",
            target_id=review.enquiry_id,
            details={"review_id": str(review.id)},
        )
        emit_event(company_id, ANSWERED, {"enquiry_id": str(review.enquiry_id)})
    return review


def approve_all(company_id: uuid.UUID, review_id: uuid.UUID, *, actor: Actor) -> VideoReview:
    """ "Approve all": only when every section is good and no change waits. It is the client's
    word; the owner still has to write it down (D81)."""
    with transaction():
        review = get_review(company_id, review_id)
        _editable(review)
        if waiting_sections(company_id, review) or any(
            each.state == "new" for each in notes_of(company_id, review.id)
        ):
            raise AppError(
                'Every section needs "Looks good", and no change may be left.',
                code="sections_wait",
                status=409,
            )
        review.state, review.answered_on = "approved", _now()
        audit(
            company_id,
            APPROVED,
            actor=actor,
            target_type="enquiry",
            target_id=review.enquiry_id,
            details={"review_id": str(review.id)},
        )
        emit_event(company_id, APPROVED, {"enquiry_id": str(review.enquiry_id)})
    return review


# --- The change list: code maps each note to the phrases (S40-05) -----------------------------


def _source_second(edit: dict[str, Any], second: float) -> float | None:
    for each in edit.get("ranges", []):
        if each["out_start"] - 1e-6 <= second <= each["out_end"] + 1e-6:
            return each["start"] + (second - each["out_start"])
    return None


def _phrase_at(edit: dict[str, Any], phrases: list[Phrase], second: float) -> Phrase | None:
    """The phrase under the second of the made video: the one said then, else the nearest."""
    source = _source_second(edit, second)
    if source is None:
        return None
    inside = [each for each in phrases if each.start - 0.05 <= source <= each.end + 0.05]
    if inside:
        return inside[0]
    return min(phrases, key=lambda each: abs((each.start + each.end) / 2 - source), default=None)


def _caption_at(edit: dict[str, Any], second: float) -> dict[str, Any] | None:
    return next(
        (each for each in edit.get("captions", []) if each["start"] <= second <= each["end"]), None
    )


def change_list(company_id: uuid.UUID, review: VideoReview) -> list[dict[str, Any]]:
    """What each new note means for the cut. No model: times and kinds are data."""
    cut = db.session.get_one(VideoCut, review.cut_id)
    edit = cut.edit_list or {}
    phrases = cutting.phrases_of_main(company_id, review.enquiry_id)
    titles = {each["number"]: each["title"] for each in sections_of(cut)}
    gone = [each for each in cut.choice.get("cut", {})]
    by_id = {each.id: each for each in phrases}
    moments = cut.choice.get("moments") or []
    order = [each.id for each in phrases]
    rows: list[dict[str, Any]] = []
    for note in notes_of(company_id, review.id):
        if note.state != "new":
            continue
        row: dict[str, Any] = {
            "note_id": str(note.id),
            "section": note.section,
            "section_title": titles.get(note.section, ""),
            "at_second": note.at_second,
            "kind": note.kind,
            "text": note.text,
            "by": note.by,
            "source": note.source,
            "rule": "free",
            "phrases": [],
            "heading_new": note.heading_new,
        }
        phrase = (
            _phrase_at(edit, phrases, note.at_second)
            if note.at_second is not None and phrases
            else None
        )
        if note.kind == "cut_this":
            row["rule"] = "must_cut" if phrase else "free"
            row["phrases"] = [phrase.id] if phrase else []
        elif note.kind == "keep_more" and note.at_second is not None:
            source = _source_second(edit, note.at_second)
            if moments and note.section and note.section <= len(moments):
                # A short: what it can take back is its dropped parts and the parts just outside
                gone = _near_a_moment(moments[note.section - 1], order)
            near = sorted(
                (
                    by_id[one]
                    for one in gone
                    if one in by_id
                    and source is not None
                    and abs(by_id[one].start - source) <= KEEP_MORE_REACH
                ),
                key=lambda each: abs(each.start - (source or 0)),
            )[:2]
            row["rule"] = "must_keep" if near else "free"
            row["phrases"] = [each.id for each in near]
        elif note.kind == "words_wrong":
            caption = _caption_at(edit, note.at_second) if note.at_second is not None else None
            row["rule"] = "words"
            row["caption"] = caption["text"] if caption else ""
            row["caption_start"] = caption["start"] if caption else None
        elif note.kind == "heading":
            row["rule"] = "heading"
        else:
            row["rule"] = "free"
        row["for_a_person"] = note.kind in FOR_A_PERSON or row["rule"] == "free"
        rows.append(row)
    return rows


def _near_a_moment(moment: dict[str, Any], order: list[str]) -> list[str]:
    """The parts a short may take back: those it dropped and the one on each side of it."""
    near = list(moment.get("drop") or [])
    if moment["first"] in order and moment["last"] in order:
        before, after = order.index(moment["first"]) - 1, order.index(moment["last"]) + 1
        near += [order[spot] for spot in (before, after) if 0 <= spot < len(order)]
    return near


def rules_for_next_round(company_id: uuid.UUID, enquiry_id: uuid.UUID) -> dict[str, Any]:
    """What the next choice of parts must hold: must-cut, must-keep and the headings."""
    review = latest_review(company_id, enquiry_id)
    if review is None:
        return {}
    rows = [each for each in notes_of(company_id, review.id) if each.state == "given"]
    out: dict[str, Any] = {
        "must_cut": [],
        "must_keep": [],
        "headings": {},
        "sentences": [],
        # The sections the client marked "Looks good", and the ones whose choice must change
        "good_sections": list(review.good_sections),
        "changed_sections": [],
        "given": len(rows),
    }
    listed = {each["note_id"]: each for each in _given_rows(company_id, review)}
    for note in rows:
        row = listed.get(str(note.id))
        if row is None:
            continue
        if note.section is not None and note.kind in ("cut_this", "keep_more", "other"):
            out["changed_sections"].append(note.section)
        if row["rule"] == "must_cut":
            out["must_cut"] += row["phrases"]
        elif row["rule"] == "must_keep":
            out["must_keep"] += row["phrases"]
        elif row["rule"] == "heading":
            out["headings"][row["section_title"]] = note.heading_new
        if note.text:
            out["sentences"].append(note.text)
    return out


def _given_rows(company_id: uuid.UUID, review: VideoReview) -> list[dict[str, Any]]:
    cut = db.session.get_one(VideoCut, review.cut_id)
    return (cut.plan or {}).get("change_list", [])


def give_round(
    company_id: uuid.UUID,
    enquiry_id: uuid.UUID,
    *,
    actor: Actor,
    free: bool = False,
    extra_minor: int | None = None,
) -> VideoReview:
    """The owner presses "Give round 2". Within the rounds of the quote it is given at once;
    beyond them the owner says first if it is free or paid for (sprint 33)."""
    from app.packs.client_work.deliveries import charge_round
    from app.packs.client_work.models import Quote

    review = latest_review(company_id, enquiry_id)
    if review is None or review.state != "answered":
        raise AppError("The client has not sent changes.", code="no_changes", status=409)
    quote = db.session.scalar(
        scoped(Quote, company_id).where(Quote.enquiry_id == enquiry_id, Quote.status == "accepted")
    )
    with transaction():
        if quote is not None and review.round >= quote.rounds_included:
            if not free and not extra_minor:
                raise AppError(
                    "This is more rounds than the quote has. Say if it is free or paid for.",
                    code="round_costs",
                    status=409,
                )
            if extra_minor and not free:
                charge_round(
                    company_id, quote, extra_minor, actor=actor, delivery_round=review.round
                )
        cut = db.session.get_one(VideoCut, review.cut_id)
        rows = change_list(company_id, review)
        cut.plan = {**cut.plan, "change_list": rows}
        for note in notes_of(company_id, review.id):
            if note.state == "new":
                note.state = "given"
        review.state = "answered"
        audit(
            company_id,
            ROUND_GIVEN,
            actor=actor,
            target_type="enquiry",
            target_id=enquiry_id,
            details={"review_id": str(review.id), "round": review.round + 1, "notes": len(rows)},
        )
        emit_event(
            company_id,
            ROUND_GIVEN,
            {"enquiry_id": str(enquiry_id), "kind": cutting.kind_key(company_id, enquiry_id)},
        )
    return review


def correct_words(
    company_id: uuid.UUID, enquiry_id: uuid.UUID, note_id: uuid.UUID, words: str
) -> None:
    """The owner types the right words for a "wrong word" note: no AI changes words."""
    cleaned = " ".join(words.split())[:LONGEST_HEADING]
    if not cleaned:
        raise ValidationFailedError("Write the right words.")
    review = latest_review(company_id, enquiry_id)
    with transaction():
        note = db.session.scalar(
            scoped(VideoReviewNote, company_id).where(VideoReviewNote.id == note_id)
        )
        if (
            review is None
            or note is None
            or note.review_id != review.id
            or note.kind != "words_wrong"
        ):
            raise AppError("This change was not found.", code="not_found", status=404)
        note.heading_new = cleaned


def apply_corrections(company_id: uuid.UUID, enquiry_id: uuid.UUID, built: dict[str, Any]) -> int:
    """Typed corrections of caption words, applied by code to the new edit list."""
    review = latest_review(company_id, enquiry_id)
    if review is None:
        return 0
    notes = {
        str(each.id): each
        for each in notes_of(company_id, review.id)
        if each.kind == "words_wrong" and each.heading_new and each.state == "given"
    }
    changed = 0
    for row in _given_rows(company_id, review):
        note = notes.get(row["note_id"])
        old = (row.get("caption") or "").replace("\n", " ").strip()
        if note is None or not old:
            continue
        for caption in built.get("captions", []):
            flat = caption["text"].replace("\n", " ")
            if old in flat:
                caption["text"] = flat.replace(old, note.heading_new)
                changed += 1
        # Big word-by-word captions: the card's words are corrected too, sharing the time.
        if built.get("caption_words"):
            built["caption_words"], done = captions_ass.replace_words(
                built["caption_words"], old, note.heading_new
            )
            changed += int(done)
    return changed


def apply_headings(choice: dict[str, Any], headings: dict[str, str]) -> dict[str, Any]:
    """New section titles, by code: the title that the client saw is replaced."""
    wanted = {key.casefold(): value for key, value in headings.items() if value}
    for section in choice.get("sections", []):
        new = wanted.get(str(section["title"]).casefold())
        if new:
            section["title"] = new
    return choice


# --- The owner's press, the final file and the delivery ---------------------------------------


def write_ok(
    company_id: uuid.UUID, enquiry_id: uuid.UUID, *, actor: Actor, user_id: int
) -> VideoCut:
    """ "Write down the client's OK": the client approved all (D81). The final file is made."""
    review = latest_review(company_id, enquiry_id)
    if review is None or review.state != "approved":
        raise AppError("The client has not approved yet.", code="not_approved", status=409)
    cut = cutting.latest_cut(company_id, enquiry_id)
    if cut is None or cut.id != review.cut_id:
        raise AppError(
            "There is a newer cut than the one the client approved.", code="old_cut", status=409
        )
    cut = cutting.press_final(
        company_id, enquiry_id, actor=actor, allow_states=("checked", "final")
    )
    with transaction():
        cut.plan = {**cut.plan, "ok_by": user_id, "client_ok": True}
        audit(
            company_id,
            OK_WRITTEN,
            actor=actor,
            target_type="enquiry",
            target_id=enquiry_id,
            details={"review_id": str(review.id)},
        )
        emit_event(company_id, OK_WRITTEN, {"enquiry_id": str(enquiry_id)})
    return cut


def _accepted_quote(company_id: uuid.UUID, enquiry_id: uuid.UUID) -> Any:
    from app.packs.client_work.models import Quote

    return db.session.scalar(
        scoped(Quote, company_id).where(Quote.enquiry_id == enquiry_id, Quote.status == "accepted")
    )


def on_final_ready(event: Any) -> None:
    """The final file is made: the job is ready, and the Delivery manager writes the message."""
    from app.packs.client_work.deliveries import job_ready

    enquiry_id = uuid.UUID(str(event.payload["enquiry_id"]))
    quote = _accepted_quote(event.company_id, enquiry_id)
    if quote is not None:
        job_ready(event.company_id, quote.id, actor=Actor.system(), force=True)


def delivery_notes(company_id: uuid.UUID, enquiry_id: uuid.UUID) -> str:
    """The notes that go with the files, written by code from data: what was done, which parts
    are AI, and the day the files are deleted."""
    cut = cutting.latest_cut(company_id, enquiry_id)
    if cut is None:
        raise AppError("There is no cut yet.", code="no_cut", status=404)
    days = int(current_app.config["MEDIA_KEEP_DAYS"])
    lines = ["DELIVERY NOTES", "", "What was done:"]
    for each in (cut.edit_list or {}).get("sections", []):
        lines.append(f"- {each['title']}")
    cuts: dict[str, int] = {}
    for reason in cut.choice.get("cut", {}).values():
        cuts[reason] = cuts.get(reason, 0) + 1
    if cuts:
        lines += [
            "",
            "What was taken out: "
            + ", ".join(
                f"{count} {cutting.REASON_WORDS.get(key, key)}" for key, count in cuts.items()
            )
            + ".",
        ]
    from app.packs.video import narrated

    base = json.loads(catalog_file("video", "delivery.json").read_text(encoding="utf-8"))
    told = narrated.is_narrated(cut)
    made_with_ai = base["ai_voice" if told else "own_media"]
    if cut.choice.get("moments"):
        # Short clips: the lines come from data (catalog/video/clips.json)
        from app.packs.video import clipping

        made_with_ai += " " + " ".join(clipping.words()["delivery_ai_lines"])
    from app.packs.video import talks

    talk_lines = talks.delivery_lines(cut) + narrated.delivery_lines(company_id, cut)
    if talk_lines:
        made_with_ai += " " + " ".join(talk_lines)
    lines += [
        "",
        made_with_ai,
        "",
        f"The files are deleted {days} days after we send them. Keep your own copy.",
    ]
    return "\n".join(lines) + "\n"


def on_delivery_sent(event: Any) -> None:
    """The owner pressed "I sent it" for the delivery of a video order: the files are kept for
    the days that are set, and the client's OK (already written down) makes the last bill."""
    from app.engine.tools.media import store
    from app.packs.client_work import deliveries
    from app.packs.client_work.models import Delivery, Quote

    delivery = db.session.scalar(
        scoped(Delivery, event.company_id).where(Delivery.id == uuid.UUID(str(event.payload["id"])))
    )
    quote = db.session.get(Quote, delivery.quote_id) if delivery else None
    if quote is None:
        return
    cut = cutting.latest_cut(event.company_id, quote.enquiry_id)
    if cut is None or not (cut.plan or {}).get("client_ok"):
        return
    days = int(current_app.config["MEDIA_KEEP_DAYS"])
    with transaction():
        until = _now() + timedelta(days=days)
        for each in store.files_of(event.company_id, "order", quote.enquiry_id):
            each.keep_until = until
        # The clips that this talk asked for are kept for the same days (S42-09)
        from app.packs.video import clip_orders

        asked = clip_orders.clip_order_of(event.company_id, quote.enquiry_id)
        for each in store.files_of(event.company_id, "order", asked.id) if asked else []:
            each.keep_until = until
    user_id = (cut.plan or {}).get("ok_by")
    if user_id:
        deliveries.write_down_ok(
            event.company_id, delivery.id, actor=Actor.system(), user_id=user_id
        )
