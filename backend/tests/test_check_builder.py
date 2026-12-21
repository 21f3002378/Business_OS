"""S6-19: check-builder, here with the stand-in model. It can fail, and creates nothing."""

import pytest
from plans import Aditi, said
from sqlalchemy import func, select

from app.cli.builder import load_businesses
from app.engine.gateway.adapters.fake import FakeAdapter
from app.extensions import db
from app.models.company import Company, CompanyPlan
from app.models.work import Task


def well_read(business: dict) -> dict:
    """What a perfect reader says, with words that stand in every text."""
    words = " ".join(business["description"].split()[:4])
    return said(
        lines=[(line, "") for line in business["lines"]]
        if business.get("lines")
        else [("classes" if "service" in business["must_have"] else "makes", "")],
        yes=dict.fromkeys(business["must_have"], words),
        no=dict.fromkeys(business["must_not_have"], words),
        limits=dict.fromkeys(business["limits"], words),
    )


@pytest.fixture
def aditi(owner_id, company_id, sent_jobs, monkeypatch) -> Aditi:
    """In a database that has a sample company, so that the check finds whom to ask."""
    return Aditi(owner_id, monkeypatch)


@pytest.fixture
def check(app, aditi, monkeypatch):
    def run(*args, reads):
        answers = iter(reads)
        monkeypatch.setattr(
            FakeAdapter, "script", staticmethod(lambda request, route: next(answers))
        )
        result = app.test_cli_runner().invoke(args=["check-builder", *args])
        db.session.expire_all()
        assert db.session.scalar(select(func.count()).select_from(CompanyPlan)) == 0
        assert not db.session.scalar(select(func.count()).where(Company.draft))
        assert set(db.session.scalars(select(Task.status))) <= {"cancelled"}
        return result

    return run


def test_a_model_that_reads_everything_well_passes(check):
    businesses = load_businesses()
    assert len(businesses) == 38

    result = check("--aside", reads=[well_read(each) for each in businesses])

    assert result.exit_code == 0, result.output
    assert "38 of 38 businesses have every department" in result.output
    assert "0 have one that must not be there. 0 miss a limit." in result.output
    assert "38 calls" in result.output


def test_a_wrong_department_is_shown_and_fails(check):
    businesses = {each["key"]: each for each in load_businesses()}
    tailor = businesses["tailor_shop"]
    answer = well_read(tailor)
    answer["departments"] = [
        each | {"needed": "yes"} for each in answer["departments"] if each["department"] != "sales"
    ]

    result = check("--only", "tailor_shop", reads=[answer])

    assert result.exit_code == 1
    assert "must not be there: inventory" in result.output


def test_what_the_text_left_open_is_asked_and_counted(check):
    businesses = {each["key"]: each for each in load_businesses()}
    playgroup = businesses["playgroup"]
    answer = well_read(playgroup) | {"limits": []}

    result = check("--only", "playgroup", reads=[answer])

    assert result.exit_code == 0, result.output
    assert "right because the owner was asked: limit:children" in result.output


def test_seven_businesses_stay_aside_until_the_measuring(check):
    open_ones = [each for each in load_businesses() if not each.get("aside")]
    assert len(open_ones) == 31

    result = check(reads=[well_read(each) for each in open_ones])

    assert result.exit_code == 0, result.output
    assert "31 of 31 businesses" in result.output
