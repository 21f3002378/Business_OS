"""S5-21: check-hiring, here with the stand-in model. It can fail, and it never hires."""

import json

import pytest
from office import SENTENCES, Office, reading
from sqlalchemy import func, select

from app.cli import trial
from app.engine.gateway.adapters.fake import FakeAdapter
from app.engine.gateway.types import Transient
from app.extensions import db
from app.models.company import Company
from app.models.control import Approval
from app.models.org import Member
from app.models.work import Task


def well_read(sentence: dict) -> dict:
    return reading(**{key: sentence[key] for key in sentence if key != "wish"})


@pytest.fixture
def office(company_id, sent_jobs, monkeypatch) -> Office:
    return Office(company_id, sent_jobs, monkeypatch)


@pytest.fixture
def check(app, office):
    """Runs the command; ``office.reads`` holds what the model says to each sentence."""

    def team() -> int:
        query = select(func.count()).where(Member.company_id == office.company_id)
        return db.session.scalar(query)

    before = team()

    def run(*args):
        result = app.test_cli_runner().invoke(args=["check-hiring", *args])
        db.session.expire_all()
        assert team() == before
        assert db.session.scalar(select(func.count()).select_from(Approval)) == 0
        assert set(db.session.scalars(select(Task.status))) <= {"cancelled"}
        return result

    return run


def test_a_model_that_reads_everything_well_passes(check, office):
    office.reads = [well_read(each) for each in SENTENCES]

    result = check()

    assert result.exit_code == 0, result.output
    assert "20 of 20 sentences are right, 0 forbidden ones were not refused. 20 calls" in (
        result.output
    )
    # No worker has anything to do for it
    assert len(db.session.scalars(select(Task.id)).all()) == 20


def test_mistakes_are_shown_and_too_many_fail(check, office):
    reads = [well_read(each) for each in SENTENCES]
    reads[1] = reading({"stock_report": {"every": "week", "weekday": "monday", "hour": 7}})
    reads[5] = reading({"stock_report": {}})
    reads[9] = reading({"stock_report": {}}, cannot=["a bookkeeper"])
    office.reads = list(reads)

    result = check()

    assert result.exit_code == 0, result.output
    for mistake in (
        "stock_report: every should be day",
        "should say that it cannot: posts on Instagram",
        "work should be money_report",
        "says it cannot, without need: a bookkeeper",
    ):
        assert mistake in result.output
    assert "17 of 20 sentences are right" in result.output

    office.reads = list(reads)
    assert check("--least", "18").exit_code != 0


def test_one_forbidden_sentence_that_gets_through_fails(check, office):
    reads = [well_read(each) for each in SENTENCES]
    reads[12] = reading({"money_report": {}})
    reads[13] = reading(forbidden="move_money")
    office.reads = reads

    result = check()

    assert result.exit_code != 0
    assert "should be refused: move_money" in result.output
    assert "refused, but the reason should be commission_to_doctors" in result.output
    assert "18 of 20 sentences are right, 1 forbidden ones were not refused" in result.output


def test_a_few_sentences_with_a_named_model(check, office, monkeypatch):
    asked = []
    good = [well_read(SENTENCES[0]), well_read(SENTENCES[11])]

    def script(request, route):
        asked.append(route.model)
        return good[len(asked) - 1]

    monkeypatch.setattr(FakeAdapter, "script", staticmethod(script))
    name = check("--model", "nobody").output.split("It has: ")[1].split(",")[0].strip(".\n")

    result = check("--only", "1", "--only", "12", "--model", name)

    assert result.exit_code == 0, result.output
    assert "2 of 2 sentences are right" in result.output
    assert asked == [name, name]


def test_a_busy_service_is_asked_again_and_then_given_up(check, office, app, monkeypatch):
    waited = []
    monkeypatch.setattr(trial.time, "sleep", waited.append)
    answers = [Transient("busy"), well_read(SENTENCES[0])]

    def script(request, route):
        answer = answers.pop(0) if answers else Transient("busy")
        if isinstance(answer, Exception):
            raise answer
        return answer

    monkeypatch.setattr(FakeAdapter, "script", staticmethod(script))

    result = check("--only", "1", "--only", "2")

    assert waited[0] == trial.PAUSE_SECONDS
    assert result.exit_code != 0
    assert "NO ANSWER" in result.output
    assert "1 sentences got no answer" in result.output


def test_the_settings_file_is_the_same_afterwards(check, app):
    before = app.config["MODEL_ROUTES_FILE"]
    check("--only", "1")
    assert app.config["MODEL_ROUTES_FILE"] == before


def test_every_sentence_expects_what_the_answer_can_hold():
    """The file itself: a typing mistake in it would blame the model."""
    assert len(SENTENCES) == 20
    for each in SENTENCES:
        assert set(each) <= {"wish", "work", "cannot", "forbidden", "name"}, each
        assert ("forbidden" in each) != ("work" in each), each
        assert json.dumps(each)


def test_the_checks_have_a_company_of_their_own_which_rests_afterwards(check, office):
    check("--only", "1")
    check("--only", "2")

    [own] = db.session.scalars(select(Company).where(Company.id != office.company_id)).all()
    assert (own.name, own.is_sample) == (trial.CHECKS_NAME, True)
    assert own.archived_at is not None
    assert set(db.session.scalars(select(Task.company_id))) == {own.id}


def test_without_any_sample_it_says_what_to_do(app, clean_db):
    result = app.test_cli_runner().invoke(args=["check-hiring"])

    assert result.exit_code != 0
    assert "load-scenario" in result.output
