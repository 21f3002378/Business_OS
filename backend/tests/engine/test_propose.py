"""``ab.propose`` reads the model's picks strictly: only listed candidates, only their own facts."""

from __future__ import annotations

from app.engine.abilities.propose import ProposeSettings, read_answer

CANDIDATES = [
    {"id": "C1", "title": "Add the social media team", "facts": ["F1", "F2"]},
    {"id": "C2", "title": "Add the support team", "facts": ["F3"]},
    {"id": "C3", "title": "Add an Analyst", "facts": ["F4"]},
    {"id": "C4", "title": "Add an Editor (a person)", "facts": ["F5"]},
]


def _read(picks, most: int = 3):
    return read_answer(ProposeSettings(to="general", most=most), CANDIDATES, {"picks": picks})


def test_a_candidate_outside_the_list_is_a_problem():
    picks, problems = _read([{"candidate": "C9", "because": ["F1"]}])
    assert picks == [] and problems == ["picks: 'C9' is not one of the candidates."]


def test_a_reason_of_another_candidate_is_refused():
    picks, problems = _read(
        [{"candidate": "C1", "because": ["F3"]}, {"candidate": "C2", "because": ["F3", "F3"]}]
    )
    assert picks == [{"candidate": "C2", "because": ["F3"]}]
    assert problems and "not facts of C1" in problems[0]
    assert _read([{"candidate": "C2", "because": []}])[1] == [
        "picks: C2 needs at least one fact as its reason."
    ]


def test_at_most_three_are_kept_and_none_twice():
    picks, problems = _read(
        [
            {"candidate": "C1", "because": ["F1"]},
            {"candidate": "C1", "because": ["F2"]},
            {"candidate": "C2", "because": ["F3"]},
            {"candidate": "C3", "because": ["F4"]},
            {"candidate": "C4", "because": ["F5"]},
        ]
    )
    assert [each["candidate"] for each in picks] == ["C1", "C2", "C3"]
    assert problems == ["picks: C1 is chosen twice.", "picks: at most 3."]
    assert _read({"no": "list"}) == ([], ["The answer does not have the asked fields."])
