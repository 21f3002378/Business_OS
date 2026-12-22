"""S37-07: phrases, numbers across files, the marks, and the compact form."""

import uuid

import pytest
from media import clip, needs_ffmpeg

from app.core.history import Actor
from app.engine.tools import jobs
from app.engine.tools.media import phrases, uploads
from app.extensions import db
from app.models.media import MediaFile, MediaTranscript

SETTINGS = phrases.video_settings()


def says(text, start, speaker=None, confidence=0.95, pace=0.3):
    """The words of a sentence, one every ``pace`` seconds, from ``start``."""
    out = []
    for number, word in enumerate(text.split()):
        at = start + number * pace
        out.append({"text": word, "start": at, "end": at + pace * 0.8,
                    "confidence": confidence, "speaker": speaker})  # fmt: skip
    return out


def end_of(words):
    return words[-1]["end"]


def test_phrases_split_at_a_pause_of_half_a_second_and_are_numbered():
    first = says("Today we talk about candles", 0)
    second = says("They smell very good", end_of(first) + 0.6)
    close = says("and they burn long", end_of(second) + 0.2)
    made = phrases.build([("f1", "main", first + second + close, "en")])["f1"]

    assert [(each.id, each.text) for each in made] == [
        ("P001", "Today we talk about candles"),
        ("P002", "They smell very good and they burn long"),
    ]
    assert made[0].pause_before is None and made[1].pause_before == pytest.approx(0.6, abs=0.01)


def test_a_change_of_speaker_splits_a_phrase_without_a_pause():
    one = says("Welcome to the show", 0, speaker="a")
    two = says("Thank you for having me", end_of(one) + 0.05, speaker="b")
    made = phrases.build([("f1", "main", one + two, "en")])["f1"]
    assert [each.speaker for each in made] == ["a", "b"]


def test_numbers_run_on_across_the_files_in_the_order_given():
    a = says("First file words", 0)
    b = says("Second file words", 0)
    made = phrases.build([("main", "main", a, "en"), ("extra", "extra", b, "en")])
    assert made["main"][0].id == "P001" and made["extra"][0].id == "P002"


def test_a_retake_is_marked_as_a_repeat_of_the_phrase_before():
    wrong = says("Today I will show you how to pour a candle", 0)
    retake = says("Today I will show you how to pour a candle properly", end_of(wrong) + 3)
    other = says("Something quite different follows here", end_of(retake) + 1)
    made = phrases.build([("f", "main", wrong + retake + other, "en")])["f"]
    assert made[1].marks["repeat_of"] == "P001"
    assert "repeat_of" not in made[0].marks and "repeat_of" not in made[2].marks


def test_a_retake_is_found_up_to_three_phrases_back_and_not_further():
    start, words = 0, []
    for text in ("Let me begin now", "One thing", "Two things", "Three things", "Let me begin now"):
        part = says(text, start)
        words += part
        start = end_of(part) + 1
    made = phrases.build([("f", "main", words, "en")])["f"]
    assert "repeat_of" not in made[4].marks  # the first is four phrases back


def test_low_confidence_marks_a_phrase_unsure():
    shaky = says("maybe this was said", 0, confidence=0.3)
    sure = says("this was clear", end_of(shaky) + 1)
    made = phrases.build([("f", "main", shaky + sure, "en")])["f"]
    assert made[0].marks.get("unsure") is True and "unsure" not in made[1].marks


def test_a_filler_is_marked_in_the_language_of_the_file():
    words = says("um so we begin", 0)
    assert phrases.build([("f", "main", words, "en")])["f"][0].marks["filler"] is True
    plain = says("so we begin", 0)
    assert "filler" not in phrases.build([("f", "main", plain, "en")])["f"][0].marks


@pytest.mark.parametrize(
    ("text", "kind"),
    [
        ("call me on 98765 43210 please", "phone"),
        ("my number is +91 98765-43210", "phone"),
        ("our sample number, 98765 -43210,", "phone"),
        ("it is nine eight seven six five four three two one zero", "phone"),
        ("write to someone@example.com", "email"),
        ("pay to shop@okaxis", "upi"),
        ("the card is 4111 1111 1111 1111", "card"),
    ],
)
def test_private_things_are_marked(text, kind):
    assert kind in phrases.private_kinds(text)


@pytest.mark.parametrize("text", ["we sold 120 candles in 3 days", "three candles and two more"])
def test_ordinary_numbers_are_not_private(text):
    assert phrases.private_kinds(text) == []


def test_the_compact_form_has_one_line_a_phrase_and_hides_what_is_private():
    first = says("I will show you how", 62.4)
    second = says("call me on 98765 43210", end_of(first) + 3.2)
    third = says("I will show you how", end_of(second) + 1.5)
    made = phrases.build([("f", "main", first + second + third, "en")])["f"]
    lines = phrases.compact(made).splitlines()

    assert lines[0].startswith("P001 01:02.4–01:03.8")
    assert lines[0].endswith("I will show you how")
    assert "[pause 3.2s]" in lines[1] and "[private: phone]" in lines[1]
    assert "98765" not in lines[1] and "(hidden)" in lines[1]
    assert "[repeat of P001]" in lines[2]
    assert len(lines) == 3


# --- The job keeps the phrases on the transcripts, across the files of one thing ---------------

USER = Actor(kind="user", id="t")


def keep(company_id, path, owner, role):
    return uploads.add_local(
        company_id, path, owner_type="order", owner_id=owner, role=role, actor=USER
    )


@needs_ffmpeg
def test_the_job_numbers_across_two_files_of_one_order(company_id, tmp_path, app, monkeypatch):
    monkeypatch.setitem(app.config, "MEDIA_DIR", str(tmp_path / "media"))
    owner = uuid.uuid4()
    extra = keep(company_id, clip(tmp_path / "e.mp4", seconds=1), owner, "extra")
    main = keep(company_id, clip(tmp_path / "m.mp4", seconds=1), owner, "main")
    for media, text in ((extra, "Extra shot words"), (main, "Main talk words")):
        db.session.add(
            MediaTranscript(
                company_id=company_id,
                file_id=media.id,
                engine="fake",
                model="f",
                language="en",
                words=says(text, 0),
                data_origin="system",
            )
        )
    db.session.commit()

    done = phrases.phrases(company_id, uuid.uuid4(), {"file_id": str(extra.id)})

    assert done["phrases"] == 1
    db.session.expire_all()
    ids = {
        db.session.get(MediaFile, row.file_id).role: row.phrases[0]["id"]
        for row in db.session.query(MediaTranscript)
    }
    assert ids == {"main": "P001", "extra": "P002"}  # the talk comes first


@needs_ffmpeg
def test_the_job_needs_the_words_first(company_id, tmp_path, app, monkeypatch):
    monkeypatch.setitem(app.config, "MEDIA_DIR", str(tmp_path / "media"))
    media = keep(company_id, clip(tmp_path / "m.mp4", seconds=1), uuid.uuid4(), "main")
    with pytest.raises(jobs.JobFailed):
        phrases.phrases(company_id, uuid.uuid4(), {"file_id": str(media.id)})


def test_a_stored_list_without_the_private_mark_gets_it_when_read():
    from types import SimpleNamespace

    from app.engine.tools.media.phrases import phrase_list

    stored = {
        "id": "P001",
        "file_id": "f",
        "start": 0.0,
        "end": 2.0,
        "text": "98765 -43210,",
        "speaker": None,
        "pause_before": None,
        "marks": {},
    }
    (phrase,) = phrase_list(SimpleNamespace(phrases=[stored]))
    assert phrase.marks["private"] == ["phone"]
