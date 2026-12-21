"""Forms that branch (S38-03): sections and fields show by what another field says."""

from datetime import date

import pytest
from pydantic import ValidationError

from app.engine.abilities.fill_form import read_answer
from app.engine.abilities.forms import Form, all_forms


def make(fields, sections=()):
    return Form.model_validate(
        {
            "key": "x",
            "title": "T",
            "about": "A",
            "words": "w",
            "fields": fields,
            "sections": sections,
        }
    )


KIND = {"key": "kind", "label": "Kind", "kind": "choice", "required": True, "options": ["a", "b"]}
HOW_MANY = {
    "key": "how_many",
    "label": "How many",
    "kind": "count",
    "required": True,
    "show_when": {"field": "kind", "in": ["a"]},
}


def test_a_hidden_required_field_is_not_missing():
    form = make([KIND, HOW_MANY])
    assert form.missing_keys({"kind": "b"}) == []
    assert form.missing_keys({"kind": "a"}) == ["how_many"]
    assert form.missing_keys({}) == ["kind"]


def test_changing_the_kind_hides_and_shows_a_section():
    form = make(
        [KIND, {**HOW_MANY, "show_when": None, "section": "more"}],
        [{"key": "more", "title": "More", "show_when": {"field": "kind", "in": ["a"]}}],
    )
    assert form.shown_keys({"kind": "a"}) == {"kind", "how_many"}
    assert form.shown_keys({"kind": "b"}) == {"kind"}
    assert form.missing_keys({"kind": "b"}) == []


def test_a_field_that_hangs_on_a_hidden_one_is_hidden_too():
    third = {
        "key": "third",
        "label": "Third",
        "kind": "text",
        "required": True,
        "show_when": {"field": "how_many", "is_set": True},
    }
    form = make([KIND, HOW_MANY, third])
    # how_many is hidden for kind b, so its stale value must not show `third`
    assert form.shown_keys({"kind": "b", "how_many": 3}) == {"kind"}
    assert form.missing_keys({"kind": "a", "how_many": 3}) == ["third"]


def test_required_when_makes_a_shown_field_a_must():
    other = {
        "key": "note",
        "label": "Note",
        "kind": "text",
        "required_when": {"field": "kind", "in": ["b"]},
    }
    form = make([KIND, other])
    assert form.missing_keys({"kind": "a"}) == []
    assert form.missing_keys({"kind": "b"}) == ["note"]


def test_several_choices_are_a_list_and_match_any():
    posted = {"key": "posted", "label": "Posted on", "kind": "choices", "options": ["x", "y", "z"]}
    only_y = {
        "key": "y_note",
        "label": "Y",
        "kind": "text",
        "required": True,
        "show_when": {"field": "posted", "in": ["y"]},
    }
    form = make([posted, only_y])
    assert form.missing_keys({"posted": ["x", "y"]}) == ["y_note"]
    assert form.missing_keys({"posted": ["x"]}) == []


def test_the_checks_refuse_an_unknown_field_a_circle_and_a_missing_section():
    with pytest.raises(ValidationError, match="unknown field"):
        make([{**HOW_MANY, "show_when": {"field": "nope", "in": ["a"]}}])
    one = {
        "key": "one",
        "label": "1",
        "kind": "text",
        "show_when": {"field": "two", "is_set": True},
    }
    two = {
        "key": "two",
        "label": "2",
        "kind": "text",
        "show_when": {"field": "one", "is_set": True},
    }
    with pytest.raises(ValidationError, match="circle"):
        make([one, two])
    with pytest.raises(ValidationError, match="no section"):
        make([{**KIND, "section": "gone"}])
    with pytest.raises(ValidationError, match="only one"):
        make([{**KIND, "show_when": {"field": "kind", "in": ["a"], "is_set": True}}])


def test_old_forms_are_unchanged():
    for form in all_forms().values():
        assert form.sections == () or form.key == "order_video"
        if form.key != "order_video":
            assert form.missing_keys({}) == [each.key for each in form.fields if each.required]


def test_a_value_of_a_hidden_field_is_dropped_when_the_answer_is_read():
    form = make([KIND, HOW_MANY, {"key": "extra", "label": "Extra", "kind": "text"}])
    answer = {
        "fields": [
            {"key": "kind", "words": "kind b please", "option": "b"},
            {"key": "how_many", "words": "5 of them", "option": ""},
        ],
        "questions": [],
        "for_the_owner": "",
        "language": "en",
    }
    texts = [{"by": "client", "text": "kind b please, 5 of them"}]
    result, problems = read_answer(form, texts, date(2026, 12, 21), answer)
    assert not problems
    assert list(result["values"]) == ["kind"]
    assert result["missing"] == []
