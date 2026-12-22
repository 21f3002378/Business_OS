"""S42-05: the files of a talk of several people, who is who, and who speaks when. Sound is made by
numpy and ffmpeg in the test's own folder; no model is called."""

import wave

import numpy as np
import pytest
from media import needs_ffmpeg
from studio import USER

from app.engine.tools.jobs import JobFailed
from app.engine.tools.media import ffmpeg, store, uploads
from app.extensions import db
from app.models.media import MediaFile, MediaTranscript
from app.packs.client_work.models import OrderDetail
from app.packs.video import finding, talks
from app.packs.video.models import VideoDoubt

RATE = 16000
SECONDS = 60


def _bursts(seed, seconds=SECONDS, level=0.3):
    rng = np.random.default_rng(seed)
    out = np.zeros(int(seconds * RATE))
    at = 0
    while True:
        at += int(rng.uniform(0.15, 0.9) * RATE)
        burst = min(int(rng.uniform(0.1, 0.8) * RATE), len(out) - at)
        if burst <= 0:
            return out
        out[at : at + burst] = rng.normal(0, level * rng.uniform(0.4, 1.0), burst)


def _wav(path, samples):
    with wave.open(str(path), "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(RATE)
        out.writeframes((np.clip(samples, -1, 1) * 32767).astype("<i2").tobytes())
    return path


def _camera(path, sound, start):
    ffmpeg.run_ffmpeg(
        ["-f", "lavfi", "-i", f"color=c=0x203040:s=320x240:r=25:d={SECONDS - start}",
         "-ss", str(start), "-i", str(sound), "-c:v", "libx264", "-preset", "ultrafast",
         "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(path)]
    )  # fmt: skip
    return path


def _details(**values):
    return {key: {"words": str(v), "value": v} for key, v in values.items()}


@pytest.fixture
def talk(studio, app, tmp_path, monkeypatch):
    """An order of the kind with a talk block, and a way to add its files."""
    monkeypatch.setitem(app.config, "MEDIA_DIR", str(tmp_path / "media"))
    enquiry = studio.enquiry()

    def brief(**values):
        db.session.add(
            OrderDetail(
                company_id=studio.company_id,
                enquiry_id=enquiry.id,
                form_key="order_video",
                form_version=2,
                details=_details(kind="podcast", **values),
                missing=[],
                questions={},
                state="complete",
                texts_hash="x",
                data_origin="entered",
            )
        )
        db.session.commit()

    def add(path, role, who=None):
        made = uploads.add_local(
            studio.company_id, path, owner_type="order", owner_id=enquiry.id, role=role, actor=USER
        )
        if who:
            store.change_role(studio.company_id, made.id, role, USER, who)
        return made

    def run(job, **more):
        return job(studio.company_id, None, {"enquiry_id": str(enquiry.id), **more})

    class Talk:
        pass

    found = Talk()
    found.company_id, found.enquiry, found.brief, found.add, found.run = (
        studio.company_id,
        enquiry,
        brief,
        add,
        run,
    )
    found.tmp = tmp_path
    return found


def _tracks(talk):
    a = _wav(talk.tmp / "a.wav", _bursts(1))
    b = _wav(talk.tmp / "b.wav", _bursts(2))
    return talk.add(a, "track", "Vikram"), talk.add(b, "track", "Asha"), a, b


def _file(talk, file_id):
    return db.session.get(MediaFile, file_id)


def test_names_are_split_by_code_and_made_up_when_missing():
    assert talks.split_names("Vikram and Asha") == ["Vikram", "Asha"]
    assert talks.split_names("Vikram, Asha & Dev aur Ira / Maya") == [
        "Vikram",
        "Asha",
        "Dev",
        "Ira",
    ]
    assert talks.split_names("x" * 60) == ["x" * 40]
    assert talks.split_names("", "Speaker {number}", 2) == ["Speaker 1", "Speaker 2"]
    assert talks.split_names("Vikram", "Speaker {number}", 2) == ["Vikram", "Speaker 2"]


@needs_ffmpeg
def test_two_tracks_and_no_main_make_a_main_mix_once(talk):
    talk.brief(speakers_count=2, speaker_names="Vikram and Asha", track_per_person=True)
    first, second, *_ = _tracks(talk)
    result = talk.run(talks.talk_files)
    assert result["tracks"] == 2 and "mixed into one main file" in result["headline"]
    files = store.files_of(talk.company_id, "order", talk.enquiry.id)
    mains = [each for each in files if each.role == "main"]
    assert [each.name for each in mains] == ["mix-of-tracks.flac"] and mains[0].kind == "audio"
    assert "gain_db" in _file(talk, first.id).attributes
    again = talk.run(talks.talk_files)
    assert (
        len(
            [
                e
                for e in store.files_of(talk.company_id, "order", talk.enquiry.id)
                if e.role == "main"
            ]
        )
        == 1
    )
    assert again["main_file"] == result["main_file"]
    for each in (first, second):
        assert _file(talk, each.id).attributes["in_step"] is True


@needs_ffmpeg
def test_a_main_given_by_the_client_is_kept_and_a_camera_is_put_in_step(talk):
    talk.brief(speakers_count=2)
    a, b = _bursts(1), _bursts(2)
    mixed = _wav(talk.tmp / "mixed.wav", a + b)
    main = talk.add(mixed, "main")
    cam = talk.add(_camera(talk.tmp / "cam.mp4", mixed, 1.3), "camera", "Asha")
    result = talk.run(talks.talk_files)
    assert result["main_file"] == str(main.id)
    attrs = _file(talk, cam.id).attributes
    assert attrs["in_step"] is True and abs(attrs["starts_at"] - 1.3) <= 0.05, attrs
    # One mixed file and two people: the speakers are told apart later
    assert _file(talk, main.id).attributes["speakers_wanted"] is True


@needs_ffmpeg
def test_a_camera_without_sound_is_not_in_step_and_says_why(talk):
    talk.brief(speakers_count=1)
    main = talk.add(_wav(talk.tmp / "m.wav", _bursts(1)), "main")
    silent = talk.tmp / "silent.mp4"
    ffmpeg.run_ffmpeg(
        ["-f", "lavfi", "-i", "color=c=0x203040:s=320x240:r=25:d=5", "-pix_fmt", "yuv420p",
         "-c:v", "libx264", "-preset", "ultrafast", str(silent)]
    )  # fmt: skip
    cam = talk.add(silent, "camera")
    talk.run(talks.talk_files)
    attrs = _file(talk, cam.id).attributes
    assert attrs["in_step"] is False and attrs["reason"] == "no_sound"
    assert main.id


def _words_for(main, seconds=SECONDS):
    """A word every second, so the labels can be read."""
    return [
        {"text": f"w{n}", "start": float(n), "end": n + 0.8, "confidence": 0.9, "speaker": None}
        for n in range(int(seconds) - 1)
    ]


def _transcript(talk, main, words):
    db.session.add(
        MediaTranscript(
            company_id=talk.company_id,
            file_id=main.id,
            engine="whisper",
            model="small",
            language="en",
            words=words,
            data_origin="system",
        )
    )
    db.session.commit()


@needs_ffmpeg
def test_speakers_job_writes_a_new_transcript_and_keeps_the_old(talk):
    talk.brief(speakers_count=2, speaker_names="Vikram and Asha", track_per_person=True)
    _tracks(talk)
    talk.run(talks.talk_files)
    main = next(
        e for e in store.files_of(talk.company_id, "order", talk.enquiry.id) if e.role == "main"
    )
    _transcript(talk, main, _words_for(main))
    result = talk.run(talks.speakers_job)
    assert result["how"] == "tracks" and set(result["names"].values()) == {"Vikram", "Asha"}
    rows = db.session.query(MediaTranscript).filter_by(file_id=main.id).all()
    assert len(rows) == 2 and sorted(each.model for each in rows) == ["small", "small+speakers"]
    newest = max(rows, key=lambda each: each.created_at)
    assert {each["speaker"] for each in newest.words} <= {"T1", "T2"}
    assert any(each.get("speaker") for each in newest.words) and newest.phrases
    assert next(r for r in rows if r.model == "small").words[0]["speaker"] is None
    assert _file(talk, main.id).attributes["speakers"]["how"] == "tracks"


@needs_ffmpeg
def test_one_voice_is_said_in_the_result(talk):
    talk.brief(speakers_count=1)
    main = talk.add(_wav(talk.tmp / "m.wav", _bursts(1)), "main")
    _transcript(talk, main, _words_for(main))
    result = talk.run(talks.speakers_job)
    assert result["how"] == "one voice" and "One voice" in result["headline"]
    assert db.session.query(MediaTranscript).filter_by(file_id=main.id).count() == 1


@needs_ffmpeg
def test_send_tracks_without_tracks_stops_with_a_sentence(talk):
    talk.brief(speakers_count=2)
    main = talk.add(_wav(talk.tmp / "m.wav", _bursts(1)), "main")
    _transcript(talk, main, _words_for(main))
    db.session.add(
        VideoDoubt(
            company_id=talk.company_id,
            enquiry_id=talk.enquiry.id,
            key="one_file_many_voices",
            source="code",
            about=[],
            question="q",
            choices=[],
            default="one_voice",
            answer="send_tracks",
            state="answered",
            data_origin="system",
        )
    )
    db.session.commit()
    with pytest.raises(JobFailed) as caught:
        talk.run(talks.speakers_job)
    assert "one sound file for each person" in str(caught.value)


@needs_ffmpeg
def test_the_doubts_of_a_talk_are_found_and_not_found_when_they_do_not_apply(talk):
    def doubts():
        material = finding.material_of(talk.company_id, talk.enquiry.id)
        return {each.key for each in finding.find_code_doubts(material)}

    talk.brief(speakers_count=2)
    talk.add(_wav(talk.tmp / "m.wav", _bursts(1)), "main")
    assert "one_file_many_voices" in doubts()
    one = talk.add(_wav(talk.tmp / "a.wav", _bursts(2)), "track", "Vikram")
    found = doubts()
    assert "one_file_many_voices" in found and "tracks_count" in found
    two = talk.add(_wav(talk.tmp / "b.wav", _bursts(3)), "track", "Asha")
    assert not doubts() & {"one_file_many_voices", "tracks_count", "not_in_step"}
    with __import__("app.core.transaction", fromlist=["transaction"]).transaction():
        two_row = db.session.get(MediaFile, two.id)
        two_row.attributes = {**two_row.attributes, "in_step": False, "reason": "no_sound"}
    assert "not_in_step" in doubts()
    assert one.id


def test_a_kind_without_a_talk_gets_none_of_these_doubts(studio):
    from test_video_brief import _order

    enquiry = _order(studio, {"kind": "talking_head"})
    material = finding.material_of(studio.company_id, enquiry.id)
    keys = {each.key for each in finding.find_code_doubts(material)}
    assert not keys & {"one_file_many_voices", "tracks_count", "not_in_step", "no_own_speech"}


def _talk_with_speakers(talk):
    talk.brief(speakers_count=2, speaker_names="Vikram and Asha", track_per_person=True)
    _tracks(talk)
    talk.run(talks.talk_files)
    main = next(
        e for e in store.files_of(talk.company_id, "order", talk.enquiry.id) if e.role == "main"
    )
    _transcript(talk, main, _words_for(main))
    talk.run(talks.speakers_job)
    return main


@needs_ffmpeg
def test_chapters_are_given_with_names_and_kept_with_a_code_card(talk):
    from app.packs.video import cutting

    _talk_with_speakers(talk)
    given = talks.given_for_chapters(talk.company_id, talk.enquiry.id)
    assert given["names"] == ["Vikram", "Asha"]
    assert {each["speaker"] for each in given["parts"] if each["speaker"]} <= {"Vikram", "Asha"}
    first, middle = given["parts"][0], given["parts"][len(given["parts"]) // 2]
    result = {
        "sections": [
            {"title": "Start", "first": first["id"], "last": middle["id"], "start": 0.0,
             "seconds": 30.0},
            {"title": "End", "first": middle["id"], "last": given["parts"][-1]["id"],
             "start": 30.0, "seconds": 28.0},
        ]
    }  # fmt: skip
    cut = talks.keep_chapters(talk.company_id, talk.enquiry.id, result, actor=USER)
    assert cut.state == "planned" and [s["title"] for s in cut.choice["sections"]] == [
        "Start",
        "End",
    ]
    text = cutting.latest_cut(talk.company_id, talk.enquiry.id).plan["text"]
    assert "1. Start" in text and "Who speaks:" in text and "Vikram" in text


@needs_ffmpeg
def test_notes_keep_the_model_text_and_the_times_come_from_code(talk):
    from app.packs.video import cutting

    _talk_with_speakers(talk)
    given = talks.given_for_chapters(talk.company_id, talk.enquiry.id)
    ids = [each["id"] for each in given["parts"]]
    talks.keep_chapters(
        talk.company_id,
        talk.enquiry.id,
        {"sections": [{"title": "All", "first": ids[0], "last": ids[-1], "start": 0.0,
                       "seconds": 58.0}]},
        actor=USER,
    )  # fmt: skip
    cut = cutting.latest_cut(talk.company_id, talk.enquiry.id)
    cut.edit_list = {"sections": [{"title": "All", "start": 0.0}]}
    db.session.commit()
    facts = talks.notes_facts(talk.company_id, talk.enquiry.id)
    assert facts["chapters"] == "All" and "Vikram" in facts["speakers"]
    talks.keep_notes(
        talk.company_id,
        talk.enquiry.id,
        "Summary: Vikram and Asha talk. They agree.\nPoints: one | two | three | four",
        actor=USER,
    )
    text = talks.notes_text(cutting.latest_cut(talk.company_id, talk.enquiry.id))
    assert "- one" in text and "0:00 All" in text


@needs_ffmpeg
def test_the_edit_of_a_talk_follows_who_speaks_with_cameras(talk):
    from app.packs.video import cutting

    talk.brief(speakers_count=2, speaker_names="Vikram and Asha", track_per_person=True)
    a, b, wav_a, wav_b = _tracks(talk)
    talk.add(_camera(talk.tmp / "ca.mp4", wav_a, 0), "camera", "Vikram")
    talk.add(_camera(talk.tmp / "cb.mp4", wav_b, 0), "camera", "Asha")
    talk.run(talks.talk_files)
    files = store.files_of(talk.company_id, "order", talk.enquiry.id)
    main = next(e for e in files if e.role == "main")
    _transcript(talk, main, _words_for(main))
    talk.run(talks.speakers_job)
    given = talks.given_for_chapters(talk.company_id, talk.enquiry.id)
    ids = [each["id"] for each in given["parts"]]
    sections = [{"title": "All", "first": ids[0], "last": ids[-1], "start": 0.0, "seconds": 58.0}]
    talks.keep_chapters(talk.company_id, talk.enquiry.id, {"sections": sections}, actor=USER)
    cutting.approve_plan(talk.company_id, talk.enquiry.id, actor=USER)
    built = cutting.build_edit_list(talk.company_id, talk.enquiry.id, actor=USER).edit_list
    assert built["loudness"] and built["talk"]["names"]
    pictures = {each["picture"]["file_id"] for each in built["ranges"] if "picture" in each}
    assert pictures <= {str(e.id) for e in files if e.role == "camera"} and pictures


@needs_ffmpeg
def test_sound_only_talk_gets_a_still_with_chapter_titles(talk):
    from app.packs.video import cutting

    main = _talk_with_speakers(talk)
    ids = [
        each["id"] for each in talks.given_for_chapters(talk.company_id, talk.enquiry.id)["parts"]
    ]
    sections = [{"title": "All", "first": ids[0], "last": ids[-1], "start": 0.0, "seconds": 58.0}]
    talks.keep_chapters(talk.company_id, talk.enquiry.id, {"sections": sections}, actor=USER)
    cutting.approve_plan(talk.company_id, talk.enquiry.id, actor=USER)
    built = cutting.build_edit_list(talk.company_id, talk.enquiry.id, actor=USER).edit_list
    assert main.kind == "audio" and built["still"]["frame"] == [1920, 1080]
    assert built["overlays"][0]["text"] == "All"
    assert not any("picture" in each for each in built["ranges"])


@needs_ffmpeg
def test_names_can_be_swapped_while_the_plan_waits_and_the_card_is_written_again(talk):
    from app.core.errors import AppError
    from app.packs.video import cutting

    _talk_with_speakers(talk)
    ids = [e["id"] for e in talks.given_for_chapters(talk.company_id, talk.enquiry.id)["parts"]]
    sections = [{"title": "All", "first": ids[0], "last": ids[-1], "start": 0.0, "seconds": 58.0}]
    talks.keep_chapters(talk.company_id, talk.enquiry.id, {"sections": sections}, actor=USER)
    cut = cutting.latest_cut(talk.company_id, talk.enquiry.id)
    before = talks.panel(cut)
    assert before["may_swap"] and {each["name"] for each in before["speakers"]} == {
        "Vikram",
        "Asha",
    }
    swapped = {before["speakers"][0]["key"]: "Asha", before["speakers"][1]["key"]: "Vikram"}
    talks.swap_names(talk.company_id, talk.enquiry.id, swapped, actor=USER)
    cut = cutting.latest_cut(talk.company_id, talk.enquiry.id)
    assert talks.panel(cut)["speakers"][0]["name"] == "Asha"
    assert f"Asha {round(100 * before['speakers'][0]['share'])}%" in cut.plan["text"]
    assert cut.state == "planned"  # nothing is approved by a swap
    with pytest.raises(AppError):  # two with one name
        talks.swap_names(talk.company_id, talk.enquiry.id, {"T1": "Asha", "T2": "Asha"}, actor=USER)
    with pytest.raises(AppError):  # not a speaker
        talks.swap_names(talk.company_id, talk.enquiry.id, {"T9": "Dev"}, actor=USER)
    cutting.approve_plan(talk.company_id, talk.enquiry.id, actor=USER)
    with pytest.raises(AppError):  # too late
        talks.swap_names(talk.company_id, talk.enquiry.id, swapped, actor=USER)
