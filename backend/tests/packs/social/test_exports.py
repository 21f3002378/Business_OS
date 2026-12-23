"""S46-10: numbers from the platforms' exports through ``social_stats``. Code recognises the
platform by its column names, leaves total rows out wherever they stand, matches rows to posted
posts (the owner's link first, then title and day), and "What worked" is the Analyst's functions
run by code: no model is called. The exports are the made-up ones of
``scripts/samples/make_social_exports.py``.
"""

from __future__ import annotations

import importlib.util
import json
import uuid
from datetime import UTC, datetime, time, timedelta
from pathlib import Path

import pytest
from social_data import a_plan, dispatch, social_on, with_team
from sqlalchemy import select
from studio import TODAY

from app.core.errors import AppError
from app.core.history import Actor
from app.engine.gateway.adapters.fake import FakeAdapter
from app.engine.tools.analysis import functions as fx
from app.engine.tools.analysis.datasets import docs
from app.extensions import db
from app.models.analysis import AnalysisResult, AnalysisSheet
from app.packs.social import exports, material
from app.packs.social.datasets import COLUMNS, read_social_posts
from app.packs.social.models import SocialPost

SAMPLES = Path(__file__).resolve().parents[4] / "scripts" / "samples"
TITLES = ["Five tips for a calm talk", "A year of our studio", "Light for a small room"]


def _script(name: str):
    spec = importlib.util.spec_from_file_location(name, SAMPLES / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def made(tmp_path):
    """The made-up exports, written for the studio's day, by their names."""
    paths = _script("make_social_exports").write(tmp_path / "exports", TODAY, TITLES)
    return {path.name: path for path in paths}


@pytest.fixture
def social(studio, owner_id):
    social_on(studio.company_id)
    studio.owner = Actor(kind="user", id=str(owner_id))
    return studio


def _posted(company_id, rows: list[dict]) -> list[SocialPost]:
    """Posted posts of an accepted plan, with the owner's link and day of **I posted it**."""
    _, posts = a_plan(company_id, [{**row, "state": "posted"} for row in rows])
    for post, row in zip(posts, rows, strict=True):
        post.posted_link = row.get("link")
        post.posted_at = datetime.combine(row["day"], time(12), tzinfo=UTC)
    db.session.commit()
    return posts


def _video(title: str, day, link: str | None = None, texts: dict | None = None) -> dict:
    return {
        "platform": "youtube",
        "format": "video",
        "day": day,
        "link": link,
        "texts": texts or {},
        "material": {
            "kind": "video",
            "title": title,
            "about": "",
            "text": "x",
            "source": {"type": "order", "id": str(uuid.uuid4()), "file_ids": []},
        },
    }


def test_made_up_exports_are_recognised_and_a_plain_sheet_is_not(social, made):
    expected = {
        "Table data.csv": "youtube",
        "Instagram posts.csv": "instagram",
        "LinkedIn posts.xlsx": "linkedin",
    }
    for name, platform in expected.items():
        _, found = exports.look(social.company_id, name, made[name].read_bytes(), None)
        assert found == platform, name
    plain = b"Day,Place,Visitors\n2026-12-01,Market,120\n2026-12-08,Fair,95\n"
    with pytest.raises(AppError) as refused:
        exports.save(social.company_id, "market.csv", plain, None, actor=social.owner)
    assert refused.value.code == "not_an_export"
    assert db.session.scalars(select(AnalysisSheet)).all() == []


def test_the_export_is_read_matched_and_what_worked_calls_no_model(social, made, monkeypatch):
    with_team(social.company_id, monkeypatch)

    def no_model(request, route):
        raise AssertionError("What worked may not call a model")

    monkeypatch.setattr(FakeAdapter, "script", staticmethod(no_model))
    by_link, by_title, too_far = _posted(
        social.company_id,
        [
            # The owner's link names the video id of the first row
            _video("A film", TODAY, link="https://youtu.be/vid000sample"),
            # No link: its title and its day (the export says a day earlier)
            _video("Whatever", TODAY - timedelta(days=1), texts={"Title": TITLES[1]}),
            # The right title, but 10 days from the export's day
            _video(TITLES[2], TODAY - timedelta(days=11)),
        ],
    )
    sheet, platform = exports.save(
        social.company_id,
        "Table data.csv",
        made["Table data.csv"].read_bytes(),
        None,
        actor=social.owner,
    )
    db.session.commit()
    assert platform == "youtube" and sheet.name.startswith("YouTube export of")
    dispatch(social)

    sheet = db.session.get(AnalysisSheet, sheet.id)
    marked = sheet.attributes[exports.SHEET_KEY]
    # 12 videos; the Total row at the top is left out
    assert (marked["rows"], marked["totals"], marked["matched"]) == (12, 1, 2)
    assert len(marked["other"]) == 10
    by_link, by_title, too_far = (
        db.session.get(SocialPost, each.id) for each in (by_link, by_title, too_far)
    )
    assert by_link.numbers["views"] == 300 and by_link.numbers["sheet_id"] == str(sheet.id)
    assert by_title.numbers["views"] > 0
    assert too_far.numbers == {}

    # What worked: answers kept by the post, lines in the pack row, facts of the next plan
    kept = db.session.scalars(
        select(AnalysisResult).where(AnalysisResult.company_id == social.company_id)
    ).all()
    assert kept and {each.asked_by for each in kept} == {"post"}
    lines = exports.worked_lines(social.company_id)
    assert 1 <= len(lines) <= exports.worked_file()["most"]
    assert all(set(each) == {"key", "text", "result_id", "on"} for each in lines)
    facts = material.facts_of(social.company_id)
    assert [each["text"] for each in facts] == [each["text"] for each in lines]
    assert facts[0]["id"] == "F1"
    page = exports.numbers_page(social.company_id)
    assert [each["platform"] for each in page["exports"]] == ["youtube"]
    assert page["exports"][0]["matched"] == 2 and len(page["answers"]) == len(lines)
    assert len(page["hints"]) == 3


def test_the_newest_export_wins_and_lines_are_kept_by_key(social, made, monkeypatch):
    with_team(social.company_id, monkeypatch)
    (post,) = _posted(
        social.company_id, [_video("A film", TODAY, link="https://youtu.be/vid000sample")]
    )
    content = made["Table data.csv"].read_bytes()
    exports.save(social.company_id, "Table data.csv", content, None, actor=social.owner)
    db.session.commit()
    dispatch(social)
    first = exports.worked_lines(social.company_id)
    newer = content.replace(b"vid000sample,", b"vid000sample,", 1).replace(b",300,", b",310,", 1)
    second, _ = exports.save(social.company_id, "Table data.csv", newer, None, actor=social.owner)
    db.session.commit()
    dispatch(social)
    post = db.session.get(SocialPost, post.id)
    assert post.numbers["sheet_id"] == str(second.id) and post.numbers["views"] == 310
    again = exports.worked_lines(social.company_id)
    assert [each["key"] for each in again] == [each["key"] for each in first]
    assert {each["result_id"] for each in again}.isdisjoint({each["result_id"] for each in first})


def test_instagram_and_linkedin_rows_are_read_with_their_kinds_and_days(social, made):
    for name, platform, count in (
        ("Instagram posts.csv", "instagram", 8),
        ("LinkedIn posts.xlsx", "linkedin", 6),
    ):
        sheet, _ = exports.save(
            social.company_id, name, made[name].read_bytes(), None, actor=social.owner
        )
        db.session.commit()
        rows, totals = exports.rows_of(sheet, exports.exports()[platform])
        assert len(rows) == count and totals == 0, name
        assert all(row["day"] is not None and row["day"] <= TODAY for row in rows), name
        assert all(row["link"].startswith("https://") for row in rows), name
    instagram = db.session.scalars(select(AnalysisSheet).order_by(AnalysisSheet.seq)).first()
    rows, _ = exports.rows_of(instagram, exports.exports()["instagram"])
    assert {row["kind"] for row in rows} == {"clip", "photo"}
    # Month first, as the platform writes it: 2 days before the studio's day
    assert rows[0]["day"] == TODAY - timedelta(days=2)


def test_the_dataset_names_no_client_and_no_amount(social, made, monkeypatch):
    with_team(social.company_id, monkeypatch)
    _posted(
        social.company_id,
        [_video("Green Leaf Cafe film", TODAY, link="https://youtu.be/vid000sample")],
    )
    exports.save(
        social.company_id,
        "Table data.csv",
        made["Table data.csv"].read_bytes(),
        None,
        actor=social.owner,
    )
    db.session.commit()
    dispatch(social)
    frame = read_social_posts(social.company_id, None, None)
    assert tuple(frame.columns) == COLUMNS
    assert len(frame) == 12
    said = json.dumps(frame.astype(str).values.tolist()).casefold()
    assert "green leaf" not in said and "vid000" not in said and "https" not in said
    assert not {"amount", "client", "customer", "title", "link"} & set(frame.columns)


def test_each_what_worked_choice_can_run_on_the_dataset():
    doc = docs()["social_posts"]
    values = {column.key: ["x"] for column in doc.columns if column.kind == "list"}
    wanted = exports.worked_file()
    assert wanted["most"] >= 1
    for each in wanted["analyses"]:
        assert each["dataset"] == "social_posts"
        assert fx.check_choice(doc, each["function"], each["settings"], values) == [], each["key"]
