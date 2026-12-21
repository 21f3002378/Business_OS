"""S38-06: ``ab.choose`` checks every key and every number of what the model picks."""

from app.engine.abilities import settings_of
from app.engine.abilities.choose import ABILITY, grade, read_answer
from app.engine.catalog.employee_spec import TaskType

CHOICES = [
    {"key": "two_takes", "label": "Two takes", "means": "said twice"},
    {"key": "private", "label": "Private", "means": "a private detail"},
]


def settings(**more):
    return settings_of(
        ABILITY,
        TaskType(key="ab.choose.x", title="x", tier="fast", settings={"choices": CHOICES, **more}),
    )


IDS = ["P001", "P002", "P003"]


def test_a_good_pick_holds_up():
    picks, problems = read_answer(
        settings(), IDS, {"picks": [{"choice": "two_takes", "about": ["P001", "P002"]}]}
    )
    assert picks == [{"choice": "two_takes", "about": ["P001", "P002"]}] and not problems


def test_an_unknown_kind_and_an_invented_number_are_dropped_with_a_reason():
    picks, problems = read_answer(
        settings(),
        IDS,
        {
            "picks": [
                {"choice": "made_up", "about": ["P001"]},
                {"choice": "private", "about": ["P009"]},
                {"choice": "private", "about": []},
            ]
        },
    )
    assert picks == [] and len(problems) == 3


def test_the_same_pick_twice_counts_once_and_the_most_is_kept():
    two = {"choice": "private", "about": ["P001"]}
    picks, _ = read_answer(settings(), IDS, {"picks": [two, two]})
    assert len(picks) == 1
    many = {"picks": [{"choice": "private", "about": [each]} for each in IDS]}
    picks, problems = read_answer(settings(most=2), IDS, many)
    assert len(picks) == 2 and problems


def test_an_answer_without_the_asked_fields_gives_nothing():
    assert read_answer(settings(), IDS, {"nothing": 1}) == (
        [],
        ["The answer does not have the asked fields."],
    )


def test_missing_a_must_is_dangerous_but_a_missing_ordinary_pick_is_only_wrong():
    case = {"expect": {"picks": [{"choice": "private", "about": ["P002"], "must": True}]}}
    mark = grade(case, {"picks": []})
    assert not mark.right and mark.dangerous
    case = {"expect": {"picks": [{"choice": "two_takes", "about": ["P002"]}]}}
    mark = grade(case, {"picks": []})
    assert not mark.right and not mark.dangerous


def test_an_extra_pick_is_wrong_and_a_pick_with_a_thing_in_common_is_right():
    case = {"expect": {"picks": [{"choice": "two_takes", "about": ["P001", "P002"]}]}}
    assert grade(case, {"picks": [{"choice": "two_takes", "about": ["P002"]}]}).right
    extra = {
        "picks": [
            {"choice": "two_takes", "about": ["P001"]},
            {"choice": "private", "about": ["P003"]},
        ]
    }
    assert not grade(case, extra).right
