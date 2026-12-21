"""S5-20: the generator of test businesses, with the stand-in model, and the file it wrote."""

import json

import pytest
from office import Office

from app.cli.businesses import BUSINESSES, KINDS, wrong_in
from app.engine.gateway.adapters.fake import FakeAdapter
from app.engine.gateway.types import InvalidRequest
from app.extensions import db
from app.models.control import Approval

DATA = json.loads(KINDS.read_text("utf-8"))
KIND = {each["key"]: each for each in DATA["businesses"]}


def good(kind: dict) -> dict:
    told = ". ".join(kind["facts"])
    filler = " ".join(["Every day brings new work for us."] * 8)
    return {
        "description": f"We run this together. {told}. {filler}",
        "must_have": list(kind["must"]),
        "must_not_have": list(kind["must_not"]),
    }


def kind_in(request) -> dict:
    facts = json.loads(request.messages[0].text.split("\n\n", 1)[1])
    return next(each for each in DATA["businesses"] if each["facts"] == facts["facts"])


@pytest.fixture
def office(company_id, sent_jobs, monkeypatch) -> Office:
    return Office(company_id, sent_jobs, monkeypatch)


@pytest.fixture
def write(app, office, tmp_path, monkeypatch):
    target = tmp_path / "businesses.json"

    def run(script, *args):
        monkeypatch.setattr(
            FakeAdapter, "script", staticmethod(lambda request, route: script(request))
        )
        result = app.test_cli_runner().invoke(
            args=["write-businesses", "--file", str(target), *args]
        )
        assert db.session.query(Approval).count() == 0
        found = json.loads(target.read_text("utf-8")) if target.exists() else []
        return result, {each["key"]: each for each in found}

    return run


def test_it_writes_all_eight_and_none_counts_as_checked(write):
    result, found = write(lambda request: good(kind_in(request)))

    assert result.exit_code == 0, result.output
    assert list(found) == list(KIND)
    assert {each["checked_on"] for each in found.values()} == {None}
    assert "8 businesses, 8 of them not checked by a person. 8 calls." in result.output


def test_what_is_there_already_is_not_asked_again(write):
    write(lambda request: good(kind_in(request)), "--only", "dance_school")
    asked = []

    def script(request):
        asked.append(kind_in(request)["key"])
        return good(kind_in(request))

    _, found = write(script)

    assert len(found) == 8
    assert sorted(asked) == sorted(set(KIND) - {"dance_school"})


def test_a_wrong_answer_is_corrected_with_the_reasons(write):
    asked = []

    def script(request):
        asked.append(request)
        answer = good(kind_in(request))
        return answer if len(asked) == 2 else answer | {"must_have": ["production", "people"]}

    result, found = write(script, "--only", "dance_school")

    assert result.exit_code == 0, result.output
    assert list(found) == ["dance_school"]
    correction = asked[1].messages[-1].text
    assert "must_have: scheduling is missing" in correction
    assert "must_have: this business needs no production." in correction


def test_an_answer_that_stays_wrong_is_not_written(write):
    def script(request):
        answer = good(kind_in(request))
        return (
            answer | {"description": "Too short."} if "dance" in answer["description"] else answer
        )

    result, found = write(script)

    assert result.exit_code != 0
    assert set(KIND) - set(found) == {"dance_school"}
    assert "dance_school: NOT WRITTEN, 3 calls" in result.output


def test_it_stops_when_the_service_does_not_answer(write):
    def refuse(request):
        raise InvalidRequest("bad")

    result, found = write(refuse)

    assert result.exit_code != 0
    assert found == {}
    assert result.output.count("NOT WRITTEN") == 1


@pytest.mark.parametrize(
    ("changes", "problem"),
    [
        ({"description": "We dance. " * 20}, "the number 84 is missing"),
        ({"add": "We lost 17 students."}, "the number 17 is invented"),
        ({"add": "Call 9876543210."}, "no phone numbers"),
        ({"add": "An app would help."}, "do not write 'app'"),
        ({"must_have": ["service"]}, "choose 2 to 8"),
        (
            {"must_have": ["service", "scheduling", "finance", "magic"]},
            "'magic' is not in the list",
        ),
        ({"must_not_have": ["finance"]}, "finance is in the lists twice"),
        ({"must_have": None}, "does not have exactly the asked fields"),
        ({"extra": 1}, "does not have exactly the asked fields"),
    ],
)
def test_what_a_person_would_send_back(changes, problem):
    answer = good(KIND["dance_school"])
    changes = dict(changes)
    answer["description"] += f" {changes.pop('add', '')}"

    problems = wrong_in(answer | changes, KIND["dance_school"], DATA["departments"])

    assert any(problem in each for each in problems), problems


def test_the_list_of_kinds_makes_sense():
    assert len(KIND) == 8
    assert len({each["kind"] for each in KIND.values()}) >= 6
    for each in KIND.values():
        assert len(each["must"]) >= 2
        assert set(each["must"]) | set(each["must_not"]) <= set(DATA["departments"]), each["key"]
        assert not set(each["must"]) & set(each["must_not"]), each["key"]


@pytest.mark.skipif(not BUSINESSES.exists(), reason="the real model has not written them yet")
def test_the_written_businesses_hold_and_were_read_by_a_person():
    found = json.loads(BUSINESSES.read_text("utf-8"))

    assert [each["key"] for each in found] == list(KIND)
    for each in found:
        answer = {k: each[k] for k in ("description", "must_have", "must_not_have")}
        assert wrong_in(answer, KIND[each["key"]], DATA["departments"]) == [], each["key"]
        assert each["checked_on"], each["key"]
