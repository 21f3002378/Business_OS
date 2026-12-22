# ruff: noqa: F811
"""S43-07: Naina's script: the facts she reads, the lines code makes, the edit of a line."""

import json

import pytest
from flask import g
from test_video_story_voice import USER, desk  # noqa: F401

from app.core.errors import AppError
from app.core.task_kinds import NeedsHelp
from app.engine.abilities import write
from app.engine.abilities.lists import TextPlan
from app.packs.video import cutting, narrated
from app.packs.video.models import VideoCut


class _Context:
    def __init__(self, found):
        self.company_id = found.studio.company_id
        self.member_id = "00000000-0000-0000-0000-000000000001"
        self.input = {"enquiry_id": str(found.enquiry.id)}


def test_split_lines_cuts_long_sentences_and_adds_nothing():
    text = "One short one. " + " ".join(f"w{n}" for n in range(30)) + ". Last, with a comma."
    lines = narrated.split_lines(text, 10)
    assert lines[0] == "One short one"
    assert all(len(each.split()) <= 10 for each in lines)
    assert (
        sum(each.startswith("w") and each[1:].isdigit() for each in " ".join(lines).split()) == 30
    )


def test_a_sentence_over_the_limit_is_a_problem():
    plan = TextPlan(about="x", most_words_a_sentence=5, longest=200)
    text = "This one has far too many words in it. Short one."
    problems = write.read_text(plan, {"a": "b"}, {"text": text})[1]
    assert any("shorter" in each for each in problems)


def test_the_script_gather_reads_the_story_and_the_length(desk):
    desk.brief(story_or_script="A shop on our street. Tea every morning.")
    given = narrated.gather_script(_Context(desk), None)
    assert given["facts"]["story_or_script"].startswith("A shop")
    assert given["language"] == "en"
    assert given["sentences"]["fewest"] <= given["sentences"]["most"]
    assert "text" not in given  # too short to be a script: the model writes


def test_a_client_script_is_split_by_code_and_needs_no_model(desk):
    story = " ".join(f"Line number {n} is here." for n in range(8))
    desk.brief(story_or_script=story)
    given = narrated.gather_script(_Context(desk), None)
    assert given["text"] == story
    made, problems = write.read_text(
        write.TextPlan(about="x", longest=600), given["facts"], {"text": given["text"]}
    )
    assert made["text"] == story and problems == []


def test_keep_script_makes_a_planned_round_with_lines(desk):
    desk.brief()
    result = {"text": "A shop opened. Tea was ready. People came."}
    narrated.keep_script(_Context(desk), None, result)
    cut = cutting.latest_cut(desk.studio.company_id, desk.enquiry.id)
    assert cut.state == "planned"
    assert [each["id"] for each in cut.choice["lines"]] == ["L01", "L02", "L03"]
    assert "3 lines" in cut.plan["text"]
    assert cut.plan["voice"] == "copy"


def test_a_bad_text_asks_for_help(desk):
    desk.brief()
    with pytest.raises(NeedsHelp):
        narrated.keep_script(_Context(desk), None, {"text": "x", "problems": ["no"]})


def test_the_owner_edits_one_line_only_while_it_waits(desk):
    desk.brief()
    narrated.keep_script(
        _Context(desk), None, {"text": "A shop opened. Tea was ready. People came."}
    )
    cid, eid = desk.studio.company_id, desk.enquiry.id
    cut = narrated.edit_line(cid, eid, "L02", "The tea was ready at six.", actor=USER)
    assert cut.choice["lines"][1]["text"] == "The tea was ready at six."
    with pytest.raises(AppError):
        narrated.edit_line(cid, eid, "L09", "No such line.", actor=USER)
    with pytest.raises(AppError):
        narrated.edit_line(cid, eid, "L01", " ".join(["word"] * 40), actor=USER)
    latest = cutting.latest_cut(cid, eid)
    latest.state = "approved"
    with pytest.raises(AppError):
        narrated.edit_line(cid, eid, "L01", "Too late now.", actor=USER)
    assert isinstance(latest, VideoCut)


def test_the_shots_gather_gives_labels_and_the_voice_times_and_keep_stores_picks(desk):
    from app.packs.video.models import VideoCut  # noqa: F401

    desk.brief()
    narrated.keep_script(
        _Context(desk), None, {"text": "A shop opened. Tea was ready. People came."}
    )
    cid, eid = desk.studio.company_id, desk.enquiry.id
    folder = narrated.order_folder(cid, eid)
    (folder / "shots").mkdir()
    frames = []
    for number in (1, 2):
        (folder / "shots" / f"thumb-S0{number}.jpg").write_bytes(b"x")
        frames.append(
            {
                "id": f"S0{number}",
                "file_id": "f",
                "start": 0,
                "end": 4,
                "seconds": 4.0 if number == 1 else None,
                "kind": "clip" if number == 1 else "photo",
                "frame": f"shots/thumb-S0{number}.jpg",
            }
        )
    (folder / "shots.json").write_text(json.dumps(frames), encoding="utf-8")
    cut = cutting.latest_cut(cid, eid)
    cut.choice = {
        **cut.choice,
        "narration": {"lines": [{"id": "L01", "start": 0.0, "end": 2.5}]},
    }
    given = narrated.gather_shots(_Context(desk), None)
    assert [each["id"] for each in given["shots"]] == ["S01", "S02"]
    assert given["shots"][1]["seconds"] == 0
    assert given["lines"][0]["seconds"] == 2.5
    narrated.keep_shots(
        _Context(desk),
        None,
        {"picks": [{"line": "L01", "shots": ["S01"]}], "by_model": False, "reason": "no_ai"},
    )
    stored = cutting.latest_cut(cid, eid).choice
    assert stored["picks"] == {"L01": ["S01"]} and stored["picked_why_not"] == "no_ai"


def test_no_shots_yet_asks_for_help(desk):
    desk.brief()
    narrated.keep_script(
        _Context(desk), None, {"text": "A shop opened. Tea was ready. People came."}
    )
    with pytest.raises(NeedsHelp):
        narrated.gather_shots(_Context(desk), None)


def _api(desk, owner_client):
    return f"/api/v1/companies/{desk.studio.company_id}/video/orders/{desk.enquiry.id}/cut"


def test_the_page_shows_lines_voices_and_pictures_and_the_owner_picks(desk, owner_client):
    from conftest import csrf_headers

    desk.brief()
    script_made = narrated.keep_script(
        _Context(desk), None, {"text": "A shop opened. Tea was ready. People came."}
    )
    assert script_made["lines"] == 3
    row = desk.valid_consent()
    g.pop("_login_user", None)
    base = _api(desk, owner_client)
    got = owner_client.get(base)
    assert got.status_code == 200, got.get_json()
    shown = got.get_json()["cut"]["told"]
    assert [each["id"] for each in shown["lines"]] == ["L01", "L02", "L03"]
    assert shown["may_edit"] and shown["mode"] == "copy"
    assert {each["consent_id"] for each in shown["options"]} == {None, str(row.id)}
    # The owner picks a standard voice, then the copy again, then edits a line
    head = csrf_headers(owner_client)
    done = owner_client.put(f"{base}/voice", json={"consent_id": None}, headers=head)
    assert done.get_json()["cut"]["told"]["mode"] == "standard"
    done = owner_client.put(f"{base}/voice", json={"consent_id": str(row.id)}, headers=head)
    assert done.get_json()["cut"]["told"]["chosen"] == str(row.id)
    bad = owner_client.put(
        f"{base}/voice",
        json={"consent_id": "00000000-0000-0000-0000-000000000009"},
        headers=head,
    )
    assert bad.status_code == 422
    done = owner_client.put(f"{base}/lines/L02", json={"text": "Tea was ready."}, headers=head)
    assert done.get_json()["cut"]["told"]["lines"][1]["text"] == "Tea was ready."
    assert owner_client.get(f"{base}/shot/S01").status_code == 404
