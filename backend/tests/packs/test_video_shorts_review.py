"""S41-08: the review of shorts (sprint 40's review, one section a short), round 2 that keeps
the good shorts, and who hears which order."""

import json

import pytest
from sqlalchemy import select
from test_video_review import KEEP, PHRASES, WORDS, _note, _review, cut  # noqa: F401

from app.core.history import Actor
from app.engine.catalog.paths import catalog_file
from app.engine.tools.media import captions_ass, edit_list
from app.engine.tools.media.phrases import Phrase
from app.extensions import db
from app.packs.video import clipping, cutting, reviewing
from app.packs.video.models import VideoCut

MOMENTS = [
    {"first": "P001", "last": "P001", "drop": [], "ids": ["P001"], "title": "Hello", "hook": "Hi",
     "seconds": 1.0},
    {"first": "P003", "last": "P004", "drop": [], "ids": ["P003", "P004"], "title": "Baking",
     "hook": "We bake", "seconds": 2.0},
    {"first": "P005", "last": "P005", "drop": [], "ids": ["P005"], "title": "Serving",
     "hook": "Serve", "seconds": 1.0},
]  # fmt: skip


@pytest.fixture
def shorts(cut, monkeypatch):  # noqa: F811
    """The cut of the review tests, made into three shorts."""
    monkeypatch.setattr(cutting, "kind_key", lambda *_: "shorts")
    studio, enquiry, row = cut
    words = [
        {"text": t, "start": s, "end": e, "confidence": 0.9, "speaker": None} for t, s, e in WORDS
    ]
    phrases = [Phrase(id=i, file_id="f", start=s, end=e, text=t) for i, s, e, t in PHRASES]
    built = [
        edit_list.build_clip(
            source=row.edit_list["source"], words=words, phrases=phrases, first=each["first"],
            last=each["last"], drop=each["drop"], title=each["title"], hook=each["hook"],
            frame=(1080, 1920), margins=captions_ass.safe_margins(None),
            caption_style="big_word", loudness=-14,
        )
        for each in MOMENTS
    ]  # fmt: skip
    row.choice = {"moments": MOMENTS, "keep": KEEP, "cut": {}, "seconds": 4.0,
                  "sections": [{"title": m["title"], "first": m["first"], "last": m["last"]}
                               for m in MOMENTS]}  # fmt: skip
    row.edit_list = edit_list.join_clips(built)
    db.session.commit()
    return cut


def test_the_review_has_one_section_a_short_and_a_note_maps_to_a_phrase_of_that_short(shorts):
    studio, enquiry, row = shorts
    review = _review(shorts)
    sections = reviewing.sections_of(row)
    assert [each["title"] for each in sections] == ["Hello", "Baking", "Serving"]
    second = sections[1]["start"] + 0.2
    _note(shorts, review, 2, second, "cut_this", "not this")
    line = reviewing.change_list(studio.company_id, review)[0]
    assert line["rule"] == "must_cut" and line["phrases"][0] in ("P003", "P004")
    assert line["section_title"] == "Baking"


def test_keep_more_for_a_short_offers_its_neighbours_outside_the_span(shorts):
    studio, enquiry, row = shorts
    review = _review(shorts)
    second = reviewing.sections_of(row)[1]["start"] + 0.2
    _note(shorts, review, 2, second, "keep_more", "the part before")
    line = reviewing.change_list(studio.company_id, review)[0]
    # The part just before the short (P002) is offered, though nothing is "cut" in a short
    assert line["rule"] == "must_keep" and "P002" in line["phrases"]


def test_round_two_keeps_the_good_shorts_unchanged_and_asks_only_for_the_others(shorts):
    studio, enquiry, row = shorts
    review = _review(shorts)
    for number in (1, 3):
        reviewing.mark_good(studio.company_id, review.id, number)
    _note(shorts, review, 2, reviewing.sections_of(row)[1]["start"] + 0.2, "cut_this", "no")
    _note(shorts, review, 3, None, "heading", "", heading_new="Serve it hot")
    reviewing.send_changes(studio.company_id, review.id, actor=Actor.system())
    reviewing.give_round(studio.company_id, enquiry.id, actor=Actor.system())
    db.session.commit()
    kept, changed = clipping.round_two(studio.company_id, enquiry.id)
    assert [each["title"] for each in kept] == ["Hello", "Serving"] and changed == 1
    given = clipping.given_for_moments(studio.company_id, enquiry.id)
    assert given["count"] == 1 and given["fixed"] == [["P001", "P001"], ["P005", "P005"]]
    # Riya found one new short; code puts the good ones back, with the new heading, in order
    found = {"first": "P003", "last": "P003", "drop": [], "ids": ["P003"], "title": "Bake",
             "hook": "Bake", "seconds": 1.0}  # fmt: skip
    new = clipping.keep_moments(
        studio.company_id, enquiry.id, {"moments": [found], "fewer_because": ""},
        actor=Actor.system(),
    )  # fmt: skip
    titles = [each["title"] for each in new.choice["moments"]]
    assert titles == ["Hello", "Bake", "Serve it hot"] and new.round == 2
    assert [each["title"] for each in new.choice["sections"]] == titles
    assert new.plan["text"].count("\n") >= 3 and new.state == "planned"


def test_a_round_with_only_words_or_headings_changes_no_short(shorts):
    studio, enquiry, row = shorts
    review = _review(shorts)
    _note(shorts, review, 3, None, "heading", "", heading_new="Serve it hot")
    reviewing.send_changes(studio.company_id, review.id, actor=Actor.system())
    reviewing.give_round(studio.company_id, enquiry.id, actor=Actor.system())
    db.session.commit()
    kept, changed = clipping.round_two(studio.company_id, enquiry.id)
    assert len(kept) == 3 and changed == 0
    assert clipping.given_for_moments(studio.company_id, enquiry.id)["count"] == 0
    assert db.session.scalars(select(VideoCut)).all()


def _workflow(key):
    return json.loads(catalog_file("workflows", f"{key}.json").read_text("utf-8"))


def test_each_kind_starts_only_its_own_workflow():
    for key, kind in (
        ("video_talking_head", "talking_head"),
        ("video_round", "talking_head"),
        ("video_shorts", "shorts"),
        ("video_shorts_round", "shorts"),
    ):
        for start in _workflow(key)["starts_when"]:
            assert start["filter"]["kind"] == kind, key
    steps = [each["key"] for each in _workflow("video_shorts")["steps"]]
    assert steps == [
        "prepare", "moments", "moments_ok", "build", "faces", "preview", "check", "final_ok",
        "final", "final_check",
    ]  # fmt: skip


def test_the_delivery_notes_of_shorts_list_the_shorts_and_say_what_ai_did(shorts):
    studio, enquiry, _ = shorts
    notes = reviewing.delivery_notes(studio.company_id, enquiry.id)
    assert "- Hello" in notes and "- Baking" in notes and "- Serving" in notes
    assert "cropped to upright by code, around the face" in notes
    assert "hook lines were written by AI and checked by code" in notes
