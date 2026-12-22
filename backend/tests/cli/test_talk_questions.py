"""The question file for ``check-talk`` stays sound, with no real model (S14-06)."""

import json
from collections import Counter

from app.cli.talk import QUESTIONS, Answered, right_way
from app.core import guide
from app.core.sentences import say

FILE = json.loads(QUESTIONS.read_text("utf-8"))
QS = FILE["questions"]


def answered(text: str = "x", people_card: dict | None = None) -> Answered:
    return Answered(text, 0.1, 0, 0, (), None, people_card)


def test_the_sections_have_their_size():
    count = Counter(each.get("section", "talk") for each in QS)
    assert count["lost"] == 10
    assert count["how_to"] == 30
    assert count["add_people"] == 13
    assert count["no_card"] == 10


def test_keys_are_unique_and_businesses_exist():
    keys = [each["key"] for each in QS]
    assert len(keys) == len(set(keys))
    assert all(each["business"] in FILE["businesses"] for each in QS)


def test_every_how_to_names_a_real_topic_that_works():
    for each in QS:
        if each.get("section") == "how_to":
            topic = guide.get(each["expect"].removeprefix("topic:"))
            assert topic is not None and topic["available"], each["key"]


def test_the_right_way_is_told_from_the_wrong():
    assert right_way("lost", answered(say("help_intro", "en") + " more"))
    assert not right_way("lost", answered("Your cash is 5."))
    topic = guide.get("add_person")
    assert right_way("topic:add_person", answered("\n".join(guide.steps(topic, "en"))))
    assert not right_way("topic:add_person", answered("Open Wallet."))
    assert right_way("people:2", answered(people_card={"rows": [{}, {}]}))
    assert not right_way("people:2", answered(people_card={"rows": [{}]}))
    assert right_way("no_people_card", answered())
    assert not right_way("no_people_card", answered(people_card={"rows": []}))
    assert not right_way("lost", answered(""))
