"""Comments pasted from a message (S40-04): the time is read by code, the kind is sorted by the
Delivery manager, the notes join the list as "pasted"."""

import pytest

from app.packs.video import pasting


@pytest.mark.parametrize(
    ("text", "second"),
    [
        ("Cut this at 2:15 please", 135.0),
        ("at 1:02:03 the music is loud", 3723.0),
        ("two minutes fifteen, remove it", 135.0),
        ("around 1 min 30 sec", 90.0),
        ("at 45 seconds the word is wrong", 45.0),
        ("twenty five seconds in", 25.0),
        ("one minute, cut", 60.0),
        ("Make the music softer", None),
        ("I have 2 reels and 3 ideas", None),
    ],
)
def test_the_second_is_read_by_code(text, second):
    assert pasting.read_time(text) == second


def test_a_message_is_cut_into_comments():
    message = "1. Cut the price part at 2:15.\n- Music is loud. Please soften it.\n\nok"
    assert pasting.split_message(message) == [
        "Cut the price part at 2:15.",
        "Music is loud.",
        "Please soften it.",
    ]


def test_a_second_goes_to_its_section():
    sections = [
        {"number": 1, "title": "A", "start": 0.0, "end": 20.0},
        {"number": 2, "title": "B", "start": 20.0, "end": 50.0},
    ]
    assert pasting.section_at(sections, 30) == 2
    assert pasting.section_at(sections, 70) == 2
    assert pasting.section_at(sections, None) == 1
    assert pasting.section_at([], 5) == 1
