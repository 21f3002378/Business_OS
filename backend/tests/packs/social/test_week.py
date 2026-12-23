"""S46-09: the week's posts. ``social.week`` asks Nikhil for the texts of the accepted posts of the
next seven days; the pack holds each post's file and its texts; **I posted it** is the owner's word
and nothing is ever posted by the app (D103). The stand-in model only; files are a few bytes."""

from __future__ import annotations

import io
import re
import uuid
import zipfile
from datetime import date, timedelta
from pathlib import Path

import pytest
from social_data import a_plan, dispatch, media, social_on, with_team
from sqlalchemy import select
from studio import USER
from test_texts import GOOD_CLIP, Nikhil

from app.core.errors import AppError, ValidationFailedError
from app.engine.tools.media import store
from app.extensions import db
from app.models.history import AuditEntry, Event
from app.packs.social import health, pack_files, week
from app.packs.social.models import SocialPost

SETTINGS = {
    "platforms": {"youtube": 2, "instagram": 4},
    "goal": "show_work",
    "tags": ["#design", "#studio", "#branding"],
    "contact_line": "Write to us on our website.",
}
TODAY = date(2026, 12, 14)  # the studio's Monday


@pytest.fixture
def social(studio):
    social_on(studio.company_id, SETTINGS)
    return studio


def _row(day: date, **more) -> dict:
    return {"day": day, **more}


def _due(company_id) -> list[str]:
    return [
        each.payload["post_id"]
        for each in db.session.scalars(
            select(Event)
            .where(Event.company_id == company_id, Event.type == week.POST_DUE)
            .order_by(Event.occurred_at)
        )
    ]


def _with_bytes(company_id, name: str, size: int = 10):
    """A ready media file with a few bytes behind it."""
    row = media(company_id, uuid.uuid4(), role="other", kind="picture")
    row.name = name
    row.size = size
    db.session.commit()
    path = store.path_of(row)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"made-up")
    return row


def test_the_week_asks_texts_only_for_accepted_posts_of_the_next_seven_days(social):
    _, (soon, last_day, later, waiting, written) = a_plan(
        social.company_id,
        [
            _row(TODAY + timedelta(days=1)),
            _row(TODAY + timedelta(days=6)),
            _row(TODAY + timedelta(days=7)),
            _row(TODAY + timedelta(days=2), state="waiting_for_clip", new_clip=True),
            _row(TODAY + timedelta(days=3), state="written", texts={"Caption": "Done."}),
        ],
    )
    _, (proposed,) = a_plan(social.company_id, [_row(TODAY + timedelta(days=1))], state="proposed")

    made = week.week_job(social.company_id, uuid.uuid4(), {})
    db.session.commit()
    assert _due(social.company_id) == [str(soon.id), str(last_day.id)]
    assert made["posts"] == 4 and made["asked"] == 2 and made["clips"] == 1
    # Asked again the same day: nothing new while the writing is on its way
    assert week.week_job(social.company_id, uuid.uuid4(), {})["asked"] == 0
    db.session.commit()
    assert len(_due(social.company_id)) == 2
    for each in (later, waiting, written, proposed):
        assert db.session.get(SocialPost, each.id).state in (
            "planned",
            "waiting_for_clip",
            "written",
        )


def test_the_owners_press_runs_the_week_once_a_day_and_nikhil_writes(social, monkeypatch):
    with pytest.raises(AppError) as refused:
        week.start(social.company_id, actor=USER)
    assert refused.value.code == "no_social_team"
    with_team(social.company_id, monkeypatch)
    clip_file = _with_bytes(social.company_id, "clip.mp4")
    _, (post,) = a_plan(
        social.company_id,
        [
            _row(
                TODAY + timedelta(days=2),
                format="clip",
                material={
                    "kind": "clip",
                    "title": "Three tips for a good logo",
                    "about": "Keep it simple.",
                    "text": "x",
                    "source": {"type": "clip", "id": str(uuid.uuid4()), "file_ids": []},
                },
                clip_file_id=clip_file.id,
            )
        ],
    )
    Nikhil(monkeypatch, GOOD_CLIP)
    task, started = week.start(social.company_id, actor=USER)
    db.session.commit()
    again, started_again = week.start(social.company_id, actor=USER)
    assert started and not started_again and again.id == task.id
    dispatch(social)
    db.session.expire_all()
    post = db.session.get(SocialPost, post.id)
    assert post.state == "ready" and post.texts["Hashtags"] == "#design #branding #studio"


def test_the_zip_holds_the_files_and_the_texts_and_no_client_name(social):
    photo = _with_bytes(social.company_id, "Green Leaf Cafe final.jpg")
    _, (with_file, outside, empty) = a_plan(
        social.company_id,
        [
            _row(
                TODAY + timedelta(days=1),
                state="ready",
                texts={"Hashtags": "#design #studio", "Caption": "A new photo."},
                material={
                    "kind": "photo",
                    "title": "Gift box",
                    "about": "",
                    "text": "x",
                    "source": {
                        "type": "item",
                        "id": str(uuid.uuid4()),
                        "file_ids": [str(photo.id)],
                    },
                },
            ),
            _row(
                TODAY + timedelta(days=3),
                platform="youtube",
                format="video",
                state="written",
                texts={"Title": "A talk about light"},
                material={
                    "kind": "video",
                    "title": "A talk about light",
                    "about": "",
                    "text": "x",
                    "source": {
                        "type": "order",
                        "id": str(uuid.uuid4()),
                        "file_ids": [],
                        "link": "https://example.com/film",
                    },
                },
            ),
            _row(TODAY + timedelta(days=4)),
        ],
    )
    name, buffer = pack_files.pack_zip(social.company_id, TODAY)
    assert name == f"posts_{TODAY.isoformat()}.zip"
    with zipfile.ZipFile(io.BytesIO(buffer.read())) as made:
        names = made.namelist()
        assert names == ["texts.txt", f"{(TODAY + timedelta(days=1)).isoformat()}_instagram_1.jpg"]
        texts = made.read("texts.txt").decode("utf-8")
    assert "green leaf" not in " ".join(names).casefold()
    # The labels in the platform's order, the link of the work outside, a post without its file
    assert texts.index("Caption: A new photo.") < texts.index("Hashtags: #design #studio")
    assert "The work is outside the app: https://example.com/film" in texts
    assert "No file yet." in texts

    shown = pack_files.week_of(social.company_id, TODAY)
    assert [each["id"] for each in shown["posts"]] == [
        str(with_file.id),
        str(outside.id),
        str(empty.id),
    ]
    first = shown["posts"][0]
    assert first["files"][0]["content_url"].endswith(f"/media/files/{photo.id}/content")
    assert shown["posts"][1]["link"] == "https://example.com/film"
    assert shown["size_bytes"] == 10 and shown["too_big"] is False


def test_a_pack_above_the_limit_says_download_one_by_one(social, monkeypatch):
    big = _with_bytes(social.company_id, "big.jpg", size=3 * pack_files.MEGABYTE)
    a_plan(
        social.company_id,
        [
            _row(
                TODAY,
                material={
                    "kind": "photo",
                    "title": "Gift box",
                    "about": "",
                    "text": "x",
                    "source": {"type": "item", "id": str(uuid.uuid4()), "file_ids": [str(big.id)]},
                },
            )
        ],
    )
    rules = pack_files.plan_rules().model_copy(update={"most_pack_mb": 2})
    monkeypatch.setattr(pack_files, "plan_rules", lambda: rules)
    with pytest.raises(AppError, match="one by one") as refused:
        pack_files.pack_zip(social.company_id, TODAY)
    assert refused.value.code == "pack_too_big"
    assert pack_files.week_of(social.company_id, TODAY)["too_big"] is True
    # A week without posts has no pack
    with pytest.raises(AppError) as none:
        pack_files.pack_zip(social.company_id, TODAY + timedelta(days=14))
    assert none.value.status == 404


def test_i_posted_it_is_the_owners_word_and_twice_is_the_same(social):
    _, (ready, planned) = a_plan(
        social.company_id,
        [
            _row(TODAY, state="ready", texts={"Caption": "Hello."}),
            _row(TODAY + timedelta(days=1)),
        ],
    )
    with pytest.raises(ValidationFailedError):
        week.mark_posted(social.company_id, ready.id, "not a link", actor=USER)
    db.session.rollback()
    link = "https://example.com/p/1"
    first = week.mark_posted(social.company_id, ready.id, link, actor=USER)
    db.session.commit()
    second = week.mark_posted(social.company_id, ready.id, "https://example.com/p/2", actor=USER)
    db.session.commit()
    assert first.id == second.id and second.state == "posted" and second.posted_link == link
    entries = db.session.scalars(select(AuditEntry).where(AuditEntry.action == week.POSTED)).all()
    assert len(entries) == 1 and entries[0].details["link"] is True
    # A post without its texts cannot be marked
    with pytest.raises(AppError) as refused:
        week.mark_posted(social.company_id, planned.id, None, actor=USER)
    assert refused.value.code == "post_not_ready"
    db.session.rollback()
    # Skipped twice: the same; a posted post cannot be skipped
    assert week.skip(social.company_id, planned.id, actor=USER).state == "skipped"
    db.session.commit()
    assert week.skip(social.company_id, planned.id, actor=USER).state == "skipped"
    with pytest.raises(AppError):
        week.skip(social.company_id, ready.id, actor=USER)
    db.session.rollback()


def test_the_social_pack_sends_nothing_anywhere():
    """No HTTP client, mail or socket in the pack's code: the owner posts (D103)."""
    folder = Path(week.__file__).parent
    sending = re.compile(
        r"^\s*(import|from)\s+(requests|httpx|aiohttp|urllib\.request|urllib3|smtplib|socket|"
        r"http\.client)\b",
        re.M,
    )
    found = [each.name for each in folder.glob("*.py") if sending.search(each.read_text("utf-8"))]
    assert found == []


def test_posts_not_marked_and_late_clips_are_signals_of_the_weekly_look(social):
    a_plan(
        social.company_id,
        [
            _row(TODAY - timedelta(days=3), state="ready", texts={"Caption": "Hi."}),
            _row(TODAY - timedelta(days=2)),
            _row(TODAY - timedelta(days=2), state="waiting_for_clip", new_clip=True),
            _row(TODAY - timedelta(days=1), state="posted", texts={"Caption": "Hi."}),
            # Of today: not late yet
            _row(TODAY),
        ],
    )
    found = {
        each.key: each.count
        for each in health.read(social.company_id, TODAY - timedelta(days=7), TODAY)
    }
    assert found == {"posts_not_marked": 2, "clips_late": 1}
    earlier = pack_files.week_of(social.company_id, TODAY)["earlier"]
    assert len(earlier) == 3
    assert any(each["note"] for each in earlier if each["state"] == "waiting_for_clip")
