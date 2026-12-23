"""S46-02: the platforms, the plan's rules and the words are data, read by a strict loader."""

from __future__ import annotations

import copy
import json

import pytest

from app.engine.abilities.lists import Line, TextPlan
from app.engine.catalog.paths import catalog_file
from app.packs.social import platforms


def _file(name: str):
    return json.loads(catalog_file("social", name).read_text(encoding="utf-8"))


def test_every_platform_loads_and_its_layout_is_a_text_layout():
    found = platforms.platforms()
    assert list(found) == ["youtube", "instagram", "linkedin"]
    for platform in found.values():
        assert all(isinstance(line, Line) for line in platform.layout)
        # The layout of a platform is a layout that ab.write can read
        TextPlan.model_validate(
            {"about": "One post.", "layout": [each.model_dump() for each in platform.layout]}
        )
        assert platform.takes()
        assert platform.source
    instagram = found["instagram"]
    assert instagram.format_for("clip", "9:16").key == "clip"
    assert instagram.format_for("video", "16:9") is None
    tags = [each for each in instagram.layout if each.tags]
    assert [(each.fewest, each.most) for each in tags] == [(3, 5)]
    rules = platforms.plan_rules()
    assert rules.most_slots == 12 and rules.plan_on_day == 25
    assert [each.key for each in rules.goals] == [
        "new_clients",
        "show_work",
        "sell_product",
        "known",
    ]


def test_a_format_with_an_unknown_kind_is_refused():
    data = _file("platforms.json")
    wrong = copy.deepcopy(data)
    wrong["platforms"][0]["formats"][0]["kinds"] = ["hologram"]
    with pytest.raises(platforms.SocialDataError, match="platforms.json is not valid"):
        platforms.check_platforms(wrong)

    wrong = copy.deepcopy(data)
    wrong["platforms"][1]["usual_time"] = "7 pm"
    with pytest.raises(platforms.SocialDataError, match="is not HH:MM"):
        platforms.check_platforms(wrong)

    wrong = copy.deepcopy(data)
    wrong["platforms"][1]["layout"][0]["most_chars"] = 0
    with pytest.raises(platforms.SocialDataError):
        platforms.check_platforms(wrong)

    wrong = copy.deepcopy(data)
    wrong["platforms"][1]["colour"] = "pink"
    with pytest.raises(platforms.SocialDataError):
        platforms.check_platforms(wrong)

    plan = _file("plan.json") | {"most_new_clips": 9}
    with pytest.raises(platforms.SocialDataError, match="plan.json is not valid"):
        platforms.check_plan(plan)


def _entries(data, path=""):
    """Every entry of the words that has an English line, with where it stands."""
    if isinstance(data, dict):
        if "en" in data:
            yield path, data
            return
        for key, value in data.items():
            yield from _entries(value, f"{path}.{key}" if path else key)


def test_every_word_has_a_hindi_line():
    found = list(_entries(platforms.words()))
    assert len(found) > 30
    for path, entry in found:
        assert entry.get("hi"), path
        # The same places to fill in, in both languages
        holes = sorted(part.split("}")[0] for part in entry["en"].split("{")[1:])
        assert holes == sorted(part.split("}")[0] for part in entry["hi"].split("{")[1:]), path
    for name in ("platforms.json",):
        for platform in _file(name)["platforms"]:
            assert platform["name"]["hi"]
            assert all(each["label"]["hi"] for each in platform["formats"])
    assert all(goal["hi"] for goal in _file("plan.json")["goals"])
    assert platforms.word("errors.no_settings") == "Choose where you post first."
