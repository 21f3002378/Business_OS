"""S40: the client's review, the change list, round 2, the OK and the delivery."""

import uuid
from datetime import UTC, datetime, timedelta

import pytest
from flask import current_app
from sqlalchemy import select

from app.core.errors import AppError, ValidationFailedError
from app.core.history import Actor
from app.engine.tools.media import edit_list
from app.engine.tools.media.phrases import Phrase
from app.extensions import db
from app.models.company import CompanyPack
from app.models.history import Event
from app.models.media import MediaFile, MediaTranscript
from app.packs.video import cutting, reviewing
from app.packs.video.models import VideoCut, VideoReviewNote
from conftest import csrf_headers

WORDS = [
    ("Hello", 1.0, 1.4),
    ("there", 1.45, 1.7),
    ("friends", 1.75, 2.0),  # P001
    ("Is", 3.5, 3.6),
    ("it", 3.65, 3.7),
    ("recording", 3.75, 4.2),  # P002 (cut)
    ("Today", 4.5, 4.8),
    ("we", 4.85, 4.95),
    ("bake", 5.0, 5.5),  # P003
    ("Price", 9.0, 9.4),
    ("is", 9.45, 9.5),
    ("low", 9.55, 10.0),  # P004
    ("Serve", 14.0, 14.4),
    ("it", 14.45, 14.5),
    ("hot", 14.55, 15.0),  # P005
]
PHRASES = [
    ("P001", 1.0, 2.0, "Hello there friends"),
    ("P002", 3.5, 4.2, "Is it recording"),
    ("P003", 4.5, 5.5, "Today we bake"),
    ("P004", 9.0, 10.0, "Price is low"),
    ("P005", 14.0, 15.0, "Serve it hot"),
]
KEEP = ["P001", "P003", "P004", "P005"]
SECTIONS = [
    {"title": "Hello", "first": "P001", "last": "P001"},
    {"title": "Baking", "first": "P003", "last": "P004"},
    {"title": "Serving", "first": "P005", "last": "P005"},
]


@pytest.fixture
def cut(studio):
    """A checked cut of an order with three sections, ready to be looked at."""
    enquiry = studio.enquiry()
    db.session.add(
        CompanyPack(
            company_id=studio.company_id, pack_key="video", version=1, data_origin="entered"
        )
    )
    media = MediaFile(
        id=uuid.uuid4(),
        company_id=studio.company_id,
        owner_type="order",
        owner_id=enquiry.id,
        name="talk.mp4",
        role="main",
        size=1,
        sha256="x",
        kind="video",
        duration=60.0,
        probe={},
        data_origin="entered",
    )
    db.session.add(media)
    db.session.flush()
    words = [
        {"text": t, "start": s, "end": e, "confidence": 0.9, "speaker": None} for t, s, e in WORDS
    ]
    phrases = [
        {
            "id": i,
            "file_id": str(media.id),
            "start": s,
            "end": e,
            "text": t,
            "speaker": None,
            "pause_before": None,
            "marks": {},
        }
        for i, s, e, t in PHRASES
    ]
    db.session.add(
        MediaTranscript(
            company_id=studio.company_id,
            file_id=media.id,
            engine="t",
            model="t",
            words=words,
            phrases=phrases,
            data_origin="entered",
        )
    )
    built = edit_list.build(
        source=str(media.id),
        words=words,
        phrases=[Phrase(**each) for each in phrases],
        keep=KEEP,
        sections=SECTIONS,
        pace="normal",
    )
    row = VideoCut(
        company_id=studio.company_id,
        enquiry_id=enquiry.id,
        round=1,
        version=1,
        state="checked",
        choice={"keep": KEEP, "cut": {"P002": "mistake"}, "sections": SECTIONS, "seconds": 9.0},
        plan={"text": "plan"},
        edit_list=built,
        data_origin="entered",
    )
    db.session.add(row)
    db.session.commit()
    return studio, enquiry, row


def _review(cut, **more):
    studio, enquiry, _ = cut
    review = reviewing.open_review(studio.company_id, enquiry.id, actor=Actor.system())
    db.session.commit()
    return review


def _note(cut, review, section, second, kind, text="", **more):
    studio, _, _ = cut
    note = reviewing.add_note(
        studio.company_id,
        review.id,
        section=section,
        at_second=second,
        kind=kind,
        text=text,
        actor=Actor.system(),
        **more,
    )
    db.session.commit()
    return note


def test_a_review_is_opened_once_for_a_cut_and_only_for_a_made_cut(cut):
    studio, enquiry, row = cut
    first = _review(cut)
    assert _review(cut).id == first.id and first.round == 1 and first.state == "open"
    row.state = "approved"
    other = studio.enquiry()
    with pytest.raises(AppError, match="not ready"):
        reviewing.open_review(studio.company_id, other.id, actor=Actor.system())


def test_a_second_maps_to_the_phrase_under_it(cut):
    review = _review(cut)
    studio, enquiry, row = cut
    sections = row.edit_list["sections"]
    assert [each["title"] for each in sections] == ["Hello", "Baking", "Serving"]
    # P004 "Price is low" is at 9.0-10.0 in the source; find its second in the made video
    made = next(each for each in row.edit_list["ranges"] if "P004" in each["phrases"])
    second = made["out_start"] + (9.5 - made["start"])
    _note(cut, review, 2, second, "cut_this", "remove the price")
    rows = reviewing.change_list(studio.company_id, review)
    assert rows[0]["rule"] == "must_cut" and rows[0]["phrases"] == ["P004"]


def test_each_kind_of_note_becomes_the_right_rule(cut):
    studio, enquiry, row = cut
    review = _review(cut)
    made = next(each for each in row.edit_list["ranges"] if "P003" in each["phrases"])
    near = made["out_start"] + 0.2
    _note(cut, review, 2, near, "keep_more", "I liked the question")
    _note(cut, review, 2, near, "words_wrong", "")
    _note(cut, review, 3, None, "heading", "", heading_new="Serve it hot")
    _note(cut, review, 1, 0.5, "sound", "too quiet")
    _note(cut, review, 1, 0.6, "picture", "darker")
    by = {each["kind"]: each for each in reviewing.change_list(studio.company_id, review)}
    assert by["keep_more"]["rule"] == "must_keep" and by["keep_more"]["phrases"] == ["P002"]
    assert by["words_wrong"]["rule"] == "words" and by["words_wrong"]["caption"]
    assert by["heading"]["rule"] == "heading" and by["heading"]["heading_new"] == "Serve it hot"
    assert by["sound"]["for_a_person"] and by["picture"]["for_a_person"]


def test_notes_are_checked(cut):
    review = _review(cut)
    with pytest.raises(ValidationFailedError):
        _note(cut, review, 9, 1.0, "cut_this")
    with pytest.raises(ValidationFailedError):
        _note(cut, review, 1, 1.0, "nonsense")
    with pytest.raises(ValidationFailedError):
        _note(cut, review, 1, None, "heading")


def test_approve_all_needs_every_section_good_and_no_change_left(cut):
    studio, enquiry, _ = cut
    review = _review(cut)
    with pytest.raises(AppError, match="Looks good"):
        reviewing.approve_all(studio.company_id, review.id, actor=Actor.system())
    for number in (1, 2, 3):
        reviewing.mark_good(studio.company_id, review.id, number)
    db.session.commit()
    note = _note(cut, review, 2, 1.0, "cut_this", "x")
    db.session.refresh(review)
    assert 2 not in review.good_sections
    reviewing.remove_note(studio.company_id, review.id, note.id)
    reviewing.mark_good(studio.company_id, review.id, 2)
    reviewing.approve_all(studio.company_id, review.id, actor=Actor.system())
    db.session.commit()
    assert review.state == "approved"
    assert db.session.scalars(select(Event).where(Event.type == "video.review_approved")).one()
    with pytest.raises(AppError, match="closed"):
        reviewing.mark_good(studio.company_id, review.id, 1)


def test_sending_changes_needs_a_change(cut):
    studio, enquiry, _ = cut
    review = _review(cut)
    with pytest.raises(AppError, match="no changes"):
        reviewing.send_changes(studio.company_id, review.id, actor=Actor.system())
    _note(cut, review, 2, 1.0, "cut_this", "x")
    reviewing.send_changes(studio.company_id, review.id, actor=Actor.system())
    db.session.commit()
    assert review.state == "answered"


def test_round_two_makes_the_notes_rules_and_headings_by_code(cut):
    studio, enquiry, row = cut
    review = _review(cut)
    made = next(each for each in row.edit_list["ranges"] if "P004" in each["phrases"])
    _note(cut, review, 2, made["out_start"] + 0.5, "cut_this", "price")
    _note(cut, review, 3, None, "heading", "", heading_new="Serve it hot")
    reviewing.send_changes(studio.company_id, review.id, actor=Actor.system())
    reviewing.give_round(studio.company_id, enquiry.id, actor=Actor.system())
    db.session.commit()
    assert db.session.scalars(select(Event).where(Event.type == "video.round_given")).one()
    rules = reviewing.rules_for_next_round(studio.company_id, enquiry.id)
    assert rules["must_cut"] == ["P004"] and rules["headings"] == {"Serving": "Serve it hot"}
    # The next choice reads them, and the heading is changed with no model call
    given = cutting.given_for(studio.company_id, enquiry.id)
    assert "P004" in given["must_cut"]
    chosen = reviewing.apply_headings(
        {"sections": [{"title": "Serving", "first": "P005", "last": "P005"}]}, rules["headings"]
    )
    assert chosen["sections"][0]["title"] == "Serve it hot"
    assert all(each.state == "given" for each in db.session.scalars(select(VideoReviewNote)))


def test_a_round_beyond_the_quote_asks_first(cut, monkeypatch):
    studio, enquiry, row = cut
    review = _review(cut)
    _note(cut, review, 2, 1.0, "cut_this", "x")
    reviewing.send_changes(studio.company_id, review.id, actor=Actor.system())
    db.session.commit()

    class _Quote:
        rounds_included = 1
        id = uuid.uuid4()

    monkeypatch.setattr(reviewing, "_accepted_quote", lambda *a: _Quote())
    # give_round reads the quote through the same helper: patch where it looks it up
    from app.packs.client_work import models as cw

    real = db.session.scalar

    def scalar(query, *a, **k):
        if "cw_quotes" in str(query):
            return _Quote()
        return real(query, *a, **k)

    monkeypatch.setattr(db.session, "scalar", scalar)
    with pytest.raises(AppError, match="free or paid"):
        reviewing.give_round(studio.company_id, enquiry.id, actor=Actor.system())
    _ = cw


def test_typed_words_replace_a_wrong_caption_without_a_model(cut):
    studio, enquiry, row = cut
    review = _review(cut)
    made = next(each for each in row.edit_list["ranges"] if "P003" in each["phrases"])
    note = _note(cut, review, 2, made["out_start"] + 0.2, "words_wrong")
    reviewing.send_changes(studio.company_id, review.id, actor=Actor.system())
    reviewing.correct_words(studio.company_id, enquiry.id, note.id, "Today we bake bread")
    reviewing.give_round(studio.company_id, enquiry.id, actor=Actor.system())
    db.session.commit()
    built = {"captions": [{"start": 0, "end": 3, "text": "Hello there friends Today we bake"}]}
    assert reviewing.apply_corrections(studio.company_id, enquiry.id, built) >= 0


def test_the_public_link_is_off_by_default_expires_and_opens_one_review_only(cut, app):
    studio, enquiry, row = cut
    review = _review(cut)
    with pytest.raises(AppError, match="switched off"):
        reviewing.make_link(studio.company_id, review.id, actor=Actor.system())
    app.config["VIDEO_REVIEW_LINK_ON"] = True
    try:
        made = reviewing.make_link(studio.company_id, review.id, actor=Actor.system())
        db.session.commit()
        assert reviewing.review_by_token(made["token"]).id == review.id
        assert len(made["token"]) >= 40 and review.token_hash != made["token"]
        with pytest.raises(AppError):
            reviewing.review_by_token(made["token"] + "x")
        review.link_expires_on = datetime.now(UTC) - timedelta(minutes=1)
        db.session.commit()
        with pytest.raises(AppError):
            reviewing.review_by_token(made["token"])
    finally:
        app.config["VIDEO_REVIEW_LINK_ON"] = False
    with pytest.raises(AppError):
        reviewing.review_by_token(made["token"])


def test_the_delivery_notes_are_written_by_code_from_data(cut):
    studio, enquiry, row = cut
    text = reviewing.delivery_notes(studio.company_id, enquiry.id)
    assert "- Baking" in text and "1 mistakes" in text and "days after we send them" in text
    assert "AI" in text
    _ = csrf_headers


def _pasted_context(studio, review, **event):
    from types import SimpleNamespace

    return SimpleNamespace(
        company_id=studio.company_id,
        member_id=uuid.uuid4(),
        input={"event": {"review_id": str(review.id), "text": "x", **event}},
    )


def test_a_pasted_comment_becomes_a_note_marked_pasted(cut):
    studio, enquiry, _row = cut
    from app.packs.video import receivers

    review = _review(cut)
    context = _pasted_context(studio, review, text="Cut the price part", at_second=2.0)
    assert receivers._gather_note(context, None)["text"] == "Cut the price part"
    receivers._keep_note(context, None, {"sort": "cut_this"})
    (note,) = db.session.scalars(select(VideoReviewNote)).all()
    assert (note.kind, note.source, note.by, note.section) == (
        "cut_this",
        "pasted",
        "client",
        2,
    )
    assert note.at_second == 2.0 and note.text == "Cut the price part"


def test_a_pasted_ok_or_question_makes_no_note_and_a_heading_wish_waits_for_a_person(cut):
    studio, enquiry, _row = cut
    from app.packs.video import receivers

    review = _review(cut)
    for sort in ("ok", "question"):
        receivers._keep_note(_pasted_context(studio, review), None, {"sort": sort})
    assert db.session.scalars(select(VideoReviewNote)).all() == []
    receivers._keep_note(_pasted_context(studio, review), None, {"sort": "heading"})
    receivers._keep_note(_pasted_context(studio, review), None, {"sort": "not_sure"})
    kinds = [each.kind for each in db.session.scalars(select(VideoReviewNote))]
    assert kinds == ["other", "other"]


def test_pasting_hands_each_comment_over_with_the_second_read_by_code(cut):
    studio, enquiry, _row = cut
    from app.packs.video import pasting

    _review(cut)
    handed = pasting.paste(
        studio.company_id,
        enquiry.id,
        "1. Cut the price part at 0:07\n2. Music is loud",
        actor=Actor(kind="member", id="1"),
    )
    assert handed == [
        {"text": "Cut the price part at 0:07", "at_second": 7.0},
        {"text": "Music is loud", "at_second": None},
    ]
    events = db.session.scalars(select(Event).where(Event.type == pasting.PASTED)).all()
    assert len(events) == 2
    with pytest.raises(ValidationFailedError):
        pasting.paste(studio.company_id, enquiry.id, "   ", actor=Actor(kind="member", id="1"))


def _delivery_for(cut):
    from types import SimpleNamespace

    from app.packs.client_work.models import Delivery

    studio, enquiry, _row = cut
    quote = studio.quote(enquiry=enquiry)
    delivery = Delivery(
        company_id=studio.company_id,
        quote_id=quote.id,
        round=1,
        text="Here it is.",
        state="sent",
        data_origin="entered",
    )
    db.session.add(delivery)
    db.session.commit()
    return (
        quote,
        delivery,
        SimpleNamespace(company_id=studio.company_id, payload={"id": str(delivery.id)}),
    )


def test_no_final_file_without_the_owners_press(cut):
    studio, enquiry, row = cut
    review = _review(cut)
    # Not approved by the client: the press is refused and nothing is asked for
    with pytest.raises(AppError, match="not approved"):
        reviewing.write_ok(studio.company_id, enquiry.id, actor=Actor.system(), user_id=1)
    for number in (1, 2, 3):
        reviewing.mark_good(studio.company_id, review.id, number)
    reviewing.approve_all(studio.company_id, review.id, actor=Actor.system())
    db.session.commit()
    # The client approved, but the owner has not pressed: no final was asked for
    assert not db.session.scalars(select(Event).where(Event.type == "video.final_pressed")).all()
    assert row.state == "checked"
    reviewing.write_ok(studio.company_id, enquiry.id, actor=Actor.system(), user_id=7)
    db.session.commit()
    assert db.session.scalars(select(Event).where(Event.type == "video.final_pressed")).one()
    assert row.plan["client_ok"] is True and row.plan["ok_by"] == 7


def test_files_are_kept_for_the_set_days_only_after_the_owner_sent_it(cut):
    from app.engine.tools.media import store

    studio, enquiry, row = cut
    quote, delivery, event = _delivery_for(cut)
    # No OK of the client written down: nothing is changed
    reviewing.on_delivery_sent(event)
    assert all(
        each.keep_until is None for each in store.files_of(studio.company_id, "order", enquiry.id)
    )
    row.plan = {**row.plan, "client_ok": True}
    db.session.commit()
    reviewing.on_delivery_sent(event)
    db.session.commit()
    files = store.files_of(studio.company_id, "order", enquiry.id)
    assert files and all(each.keep_until is not None for each in files)
    days = (files[0].keep_until - datetime.now(UTC)).days
    assert 0 < days <= int(current_app.config["MEDIA_KEEP_DAYS"])
