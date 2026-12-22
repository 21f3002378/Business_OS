"""S38-06: the doubts that code finds, and how they are written down."""

import uuid
from datetime import UTC, datetime

from sqlalchemy import select
from studio import USER  # noqa: F401

from app.core.history import Actor
from app.engine.tools.media.phrases import Phrase
from app.extensions import db
from app.models.history import Event
from app.models.media import MediaFile
from app.packs.video import finding
from app.packs.video.doubts import all_doubts, editor_kinds
from app.packs.video.finding import Found, Material
from app.packs.video.models import VideoDoubt


def video(role="main", seconds=180.0, width=1920, height=1080, **probe):
    return MediaFile(
        id=uuid.uuid4(),
        name=f"{role}.mp4",
        role=role,
        kind="video",
        duration=seconds,
        probe={"width": width, "height": height, **probe},
        created_at=datetime.now(UTC),
    )


def sound(role="music", seconds=60.0):
    return MediaFile(
        id=uuid.uuid4(),
        name=f"{role}.wav",
        role=role,
        kind="audio",
        duration=seconds,
        probe={},
        created_at=datetime.now(UTC),
    )


def phrase(number, text, start, **marks):
    return Phrase(
        id=f"P{number:03d}", file_id="f", start=start, end=start + 3, text=text, marks=marks
    )


def keys(found):
    return [each.key for each in found]


def material(files, phrases=(), **details):
    made = Material(
        details={key: {"value": value} for key, value in details.items()},
        files=list(files),
        phrases=list(phrases),
    )
    return made


def test_a_repeated_take_is_one_doubt_with_both_moments():
    phrases = [
        phrase(1, "Now the seeds.", 78),
        phrase(2, "Basil is the easiest.", 80),
        phrase(3, "Now the seeds.", 89, repeat_of="P001"),
        phrase(4, "Basil is the easiest.", 92, repeat_of="P002"),
    ]
    found = finding.find_code_doubts(material([video()], phrases))
    takes = [each for each in found if each.key == "two_takes"]
    assert len(takes) == 1
    assert takes[0].about == ("P001", "P002", "P003", "P004")
    assert dict(takes[0].slots)["where"] == "01:18 and 01:29"


def test_private_things_are_asked_without_saying_them():
    phrases = [phrase(1, "call 98765 43210", 160, private=["phone"])]
    found = finding.find_code_doubts(material([video()], phrases))
    private = next(each for each in found if each.key == "private")
    assert private.about == ("P001",)
    assert "98765" not in str(private.slots)
    assert "phone" in str(private.slots)


def test_footage_shorter_than_the_length_asked_for():
    short = finding.find_code_doubts(material([video(seconds=40)], length="one_to_three_min"))
    assert "too_short" in keys(short)
    enough = finding.find_code_doubts(material([video(seconds=120)], length="one_to_three_min"))
    assert "too_short" not in keys(enough)
    none_asked = finding.find_code_doubts(material([video(seconds=5)]))
    assert "too_short" not in keys(none_asked)


def test_music_shorter_than_the_video_and_a_longer_one_is_fine():
    assert "music_short" in keys(finding.find_code_doubts(material([video(), sound(seconds=60)])))
    assert "music_short" not in keys(
        finding.find_code_doubts(material([video(), sound(seconds=300)]))
    )


def test_files_of_different_shapes_and_a_very_quiet_sound():
    mixed = [video(), video("extra", width=1080, height=1920)]
    assert "shapes" in keys(finding.find_code_doubts(material(mixed)))
    assert "quiet" in keys(finding.find_code_doubts(material([video(integrated_lufs=-35.0)])))
    assert "quiet" not in keys(finding.find_code_doubts(material([video(integrated_lufs=-18.0)])))


def test_no_main_file_when_no_video_has_the_role():
    assert "no_main" in keys(finding.find_code_doubts(material([video("unknown")])))
    assert "no_main" not in keys(finding.find_code_doubts(material([video("main")])))
    assert finding.main_file([video("unknown", 10), video("unknown", 50)]).duration == 50


def test_two_files_with_the_same_words_are_found():
    one, two = video(), video("extra")
    words = [phrase(n, f"Sentence number {n}", n * 4) for n in range(1, 11)]
    made = Material(details={}, files=[one, two], phrases=words)
    made.by_file = {str(one.id): words, str(two.id): list(words)}
    assert "same_words" in keys(finding.find_code_doubts(made))


def test_only_a_real_sentence_that_was_unsure_is_asked():
    short = [phrase(1, "Okay.", 1, unsure=True)]
    assert "unsure_words" not in keys(finding.find_code_doubts(material([video()], short)))
    real = [phrase(1, "The mix goes in the oven for an hour.", 1, unsure=True)]
    assert "unsure_words" in keys(finding.find_code_doubts(material([video()], real)))


def test_a_mix_of_languages_with_words_on_the_screen_asks_which_language():
    mixed = [phrase(1, "Aaj hum बनाएँगे a simple recipe for you, बहुत आसान", 1)]
    asked = material([video()], mixed, captions="simple")
    assert "language_mix" in keys(finding.find_code_doubts(asked))
    assert "language_mix" not in keys(finding.find_code_doubts(material([video()], mixed)))
    said = material([video()], mixed, captions="simple", captions_language="hindi")
    assert "language_mix" not in keys(finding.find_code_doubts(said))


def test_every_doubt_has_a_default_among_its_choices_and_the_editor_kinds_match_the_post():
    for kind in all_doubts().values():
        assert kind.default in {each.key for each in kind.choices}
    import json

    from app.engine.catalog.paths import catalog_dir

    post = json.loads((catalog_dir("agents") / "video_editor.json").read_text("utf-8"))
    chosen = {each["key"] for each in post["task_types"][0]["settings"]["choices"]}
    assert chosen == {each.key for each in editor_kinds()}


def _order(studio):
    return studio.enquiry()


def test_doubts_are_written_once_with_the_question_from_data_and_one_event(studio):
    enquiry = _order(studio)
    found = [Found("too_short", (), (("have", "40 s"), ("want", "one to three min")))]
    made = finding.write_doubts(studio.company_id, enquiry.id, found, actor=Actor.system())
    db.session.commit()
    assert len(made) == 1
    row = made[0]
    assert (
        row.question
        == "Your footage is 40 s long, and you asked for one to three min. What should we do?"
    )
    assert row.default == "shorter" and row.state == "found" and row.source == "code"
    again = finding.write_doubts(studio.company_id, enquiry.id, found, actor=Actor.system())
    assert again == []
    assert db.session.scalars(select(VideoDoubt)).all().__len__() == 1
    events = db.session.scalars(select(Event).where(Event.type == "video.doubts_ready")).all()
    assert len(events) == 1


def test_a_kind_from_the_wrong_source_is_not_written(studio):
    enquiry = _order(studio)
    # "quiet" is for code only: a pick of the model cannot make it
    found = [Found("quiet", (), (), source="editor")]
    assert finding.write_doubts(studio.company_id, enquiry.id, found, actor=Actor.system()) == []


def _editor_task(studio, monkeypatch, picks):
    """The Video editor, an AI post, is asked for the doubts of an order; the stand-in model
    answers with ``picks``."""
    from studio import USER as who

    from app.engine.execution import execute_task
    from app.engine.gateway.adapters.fake import FakeAdapter
    from app.services.company import posts
    from app.services.work.tasks import create_task

    monkeypatch.setattr(posts, "exam_results", lambda role, work: (("ok",), True))
    posts.add_ai_post(studio.company_id, "video_editor", name=None, actor=who)
    db.session.commit()
    inner = FakeAdapter.script
    seen = []

    def script(request, route):
        if "picks" in request.output_schema["properties"]:
            seen.append(str(request.messages))
            return {"picks": picks}
        return inner(request, route)

    monkeypatch.setattr(FakeAdapter, "script", staticmethod(script))
    enquiry = studio.enquiry()
    member = studio.member("video_editor")
    task, _ = create_task(
        studio.company_id,
        type="ab.choose.doubts",
        title="Find the doubts",
        member=member,
        actor=who,
        input={"enquiry_id": str(enquiry.id)},
    )
    db.session.commit()
    execute_task(task.id)
    return enquiry, seen


def _talk(studio, enquiry, texts, marks=None):
    """A main file with numbered phrases, as the media steps leave it."""
    from app.models.media import MediaTranscript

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
        duration=100.0,
        probe={},
        data_origin="entered",
    )
    db.session.add(media)
    db.session.flush()
    phrases = [
        {
            "id": f"P{number:03d}",
            "file_id": str(media.id),
            "start": number * 4.0,
            "end": number * 4.0 + 3,
            "text": text,
            "speaker": None,
            "pause_before": None,
            "marks": (marks or {}).get(number, {}),
        }
        for number, text in enumerate(texts, 1)
    ]
    db.session.add(
        MediaTranscript(
            company_id=studio.company_id,
            file_id=media.id,
            engine="test",
            model="test",
            words=[],
            phrases=phrases,
            data_origin="entered",
        )
    )
    db.session.commit()


def test_the_editor_gets_the_phrases_and_never_the_private_text(studio, monkeypatch):
    from app.engine.execution import execute_task  # noqa: F401

    enquiry = studio.enquiry()
    # The talk has to exist before the task: make the order first, then ask
    _talk(
        studio,
        enquiry,
        ["Welcome.", "My number is 98765 43210.", "Grow herbs in a pot."],
        {2: {"private": ["phone"]}},
    )
    monkeypatch.setattr(studio, "enquiry", lambda *a, **k: enquiry)
    picks = [{"choice": "off_topic", "about": ["P003"]}]
    _, seen = _editor_task(studio, monkeypatch, picks)
    assert seen and "98765" not in seen[0] and "(hidden)" in seen[0]
    rows = db.session.scalars(select(VideoDoubt).order_by(VideoDoubt.seq)).all()
    assert {(each.key, each.source) for each in rows} == {
        ("private", "code"),
        ("off_topic", "editor"),
    }
    off = next(each for each in rows if each.key == "off_topic")
    assert "Grow herbs in a pot." in off.question and off.default == "keep"
    private = next(each for each in rows if each.key == "private")
    assert "98765" not in private.question


def test_a_pick_of_a_made_up_number_writes_nothing(studio, monkeypatch):
    enquiry = studio.enquiry()
    _talk(studio, enquiry, ["Welcome.", "Grow herbs in a pot."])
    monkeypatch.setattr(studio, "enquiry", lambda *a, **k: enquiry)
    _editor_task(studio, monkeypatch, [{"choice": "off_topic", "about": ["P099"]}])
    assert db.session.scalars(select(VideoDoubt)).all() == []
