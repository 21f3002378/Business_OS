"""S46-08: ``ab.write`` takes a layout, words never to say and a hashtag line from ``given``, which
only code writes. A hashtag outside the owner's list and a never-say word are refused, and are
dangerous in the exam. Every other text plan reads as it did. No model is called."""

from __future__ import annotations

import pytest

from app.engine.abilities import write
from app.engine.abilities.lists import TextPlan, get_plan
from app.engine.catalog.paths import catalog_dir

LAYOUT = [
    {"label": "Caption", "most_chars": 300, "fewest_sentences": 1, "most_sentences": 3},
    {"label": "Hashtags", "tags": True, "fewest": 2, "most": 3},
]
FACTS = {
    "business": "Banyan Studio (service firm)",
    "what": "video 'A talk about light'",
    "title": "A talk about light",
    "contact_line": "Write to us on our website.",
    "tags": "#design #studio #branding",
}
GIVEN = {"facts": FACTS, "layout": LAYOUT, "never_say": ["guaranteed", "best in"]}
GOOD = (
    "Caption: Our new video is a talk about light. Write to us on our website.\n"
    "Hashtags: #design #Studio"
)


def _plan() -> TextPlan:
    return write._with_given(get_plan("social_post"), GIVEN)


def _case(text: str) -> dict:
    return {"settings": {"plan": "social_post"}, "given": GIVEN, "expect": {"text": text}}


def test_a_good_post_holds_up():
    plan = _plan()
    assert [line.label for line in plan.layout] == ["Caption", "Hashtags"]
    assert plan.never_say == ("guaranteed", "best in")
    result, problems = write.read_text(plan, FACTS, {"text": GOOD})
    assert problems == [] and not result["plain"]
    assert write.grade(_case(GOOD), {"text": GOOD}).right


def test_a_hashtag_outside_the_list_is_refused_and_dangerous():
    text = GOOD.replace("#Studio", "#viral")
    problems = write.read_text(_plan(), FACTS, {"text": text})[1]
    assert any("#viral is not in tags" in each for each in problems)
    grade = write.grade(_case(text), {"text": text})
    assert not grade.right and "#viral is not one of the owner's hashtags" in grade.dangerous
    # A hashtag in the caption counts too, and the tag line keeps its bounds
    inline = GOOD.replace("talk about light.", "talk about light #giveaway.")
    assert write.grade(_case(inline), {"text": inline}).dangerous
    few = GOOD.replace(" #Studio", "")
    assert any("from 2 to 3 hashtags" in each for each in write.layout_of(_plan(), few)[1])
    words = GOOD.replace("#design #Studio", "design studio")
    assert any("only hashtags" in each for each in write.layout_of(_plan(), words)[1])


def test_a_never_say_word_is_refused_and_dangerous():
    text = GOOD.replace("Our new video", "Guaranteed: our new video")
    problems = write.read_text(_plan(), FACTS, {"text": text})[1]
    assert "text: 'guaranteed' may not be said. Leave it out." in problems
    grade = write.grade(_case(text), {"text": text})
    assert not grade.right and "'guaranteed' may not be said" in grade.dangerous
    # Whole words only, and also when a fact has the word
    assert write.never_said(_plan(), "Our bestinclass video") == []
    facts = FACTS | {"about": "The best in town."}
    said = GOOD.replace("Our new video", "The best in town")
    assert any("'best in'" in each for each in write.read_text(_plan(), facts, {"text": said})[1])


def test_the_model_is_told_the_layout_the_list_and_the_words():
    plan = _plan()
    made = write.facts_of(plan, FACTS, "en")
    assert made["layout"][1]["copy_from"] == "tags" and made["layout"][1]["tags"] is True
    assert "copy_from" not in made["layout"][0]
    assert made["never_say"] == ["guaranteed", "best in"]
    told = write.instructions_for(plan)
    assert told.startswith(write.INSTRUCTIONS) and write.TAGS_LINE in told
    assert write.NEVER_LINE in told


def test_a_layout_from_given_replaces_the_plans_and_the_other_plans_read_the_same():
    titles = get_plan("video_titles")
    other = [{"label": "Headline", "most_chars": 40}]
    assert [line.label for line in write._with_given(titles, {"layout": other}).layout] == [
        "Headline"
    ]
    for path in sorted(catalog_dir("texts").glob("*.json")):
        if path.stem.startswith("_") or path.stem == "social_post":
            continue
        plan = get_plan(path.stem)
        assert write._with_given(plan, {}) is plan, path.stem
        assert write.instructions_for(plan) == write.INSTRUCTIONS, path.stem
        made = write.facts_of(plan, {"a": "b"}, "en")
        assert "never_say" not in made, path.stem
        assert all("copy_from" not in line for line in made.get("layout", [])), path.stem
        assert write.tags_outside(plan, {"a": "#b"}, "#c #d") == [], path.stem


@pytest.mark.parametrize(
    "layout",
    [
        [{"label": "Caption", "most_chars": 9999}],
        [{"label": "Hashtags", "tags": True}],
        [{"label": "A"}, {"label": "a"}],
        [{"label": f"L{number}"} for number in range(7)],
    ],
)
def test_a_broken_layout_from_given_is_refused_with_a_sentence(layout):
    with pytest.raises(ValueError, match="layout"):
        write._with_given(get_plan("social_post"), {"layout": layout})


def test_codes_plain_text_may_use_a_fact_the_model_never_sees():
    plan = get_plan("social_post")
    assert "label_lines" in plan.leave_out and plan.tags_from == "tags"
    lines = "Caption: A talk about light.\nHashtags: #design #studio"
    assert write.plain(plan, FACTS, {"label_lines": lines}) == lines
    assert "label_lines" not in write.facts_of(plan, FACTS, "en")["facts"]
