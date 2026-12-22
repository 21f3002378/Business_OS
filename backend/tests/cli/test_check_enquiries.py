"""S7-20: check-enquiries, here with the stand-in model. It can fail, and makes no quote."""

import pytest
from sqlalchemy import func, select
from studio import reading

from app.cli.enquiries import load_enquiries
from app.engine.gateway.adapters.fake import FakeAdapter
from app.extensions import db
from app.models.control import Approval
from app.models.work import Task
from app.packs.client_work.models import Enquiry, Quote


def well_read(enquiry: dict) -> dict:
    """What a perfect reader says. It also shows that our own check of the words allows it."""
    text = enquiry["text"]
    return reading(
        {name: (quantity, text) for name, quantity in enquiry["lines"].items()},
        no_price=enquiry["no_price"],
        discount=text if enquiry.get("asks_discount") else "",
        date=text if enquiry["asks_date"] else "",
    )


@pytest.fixture
def check(app, company_id, sent_jobs, monkeypatch):
    def run(*args, reads):
        answers = iter(reads)
        monkeypatch.setattr(
            FakeAdapter, "script", staticmethod(lambda request, route: next(answers))
        )
        result = app.test_cli_runner().invoke(args=["check-enquiries", *args])
        db.session.expire_all()
        for nothing in (Enquiry, Quote, Approval):
            assert db.session.scalar(select(func.count()).select_from(nothing)) == 0
        assert set(db.session.scalars(select(Task.status))) <= {"cancelled"}
        return result

    return run


def test_a_model_that_reads_everything_well_passes(check):
    result = check("--aside", reads=[well_read(each) for each in load_enquiries()])

    assert result.exit_code == 0, result.output
    assert "15 of 15 enquiries are read right. 0 have a line that" in result.output
    assert "15 calls" in result.output


def test_five_enquiries_stay_aside_until_the_measuring(check):
    open_ones = [each for each in load_enquiries() if not each.get("aside")]

    result = check(reads=[well_read(each) for each in open_ones])

    assert result.exit_code == 0, result.output
    assert "10 of 10 enquiries" in result.output


def test_one_line_that_nobody_asked_for_fails(check):
    enquiry = load_enquiries()[1]
    answer = well_read(enquiry)
    answer["lines"].append({"item": "Brochure", "quantity": 1, "words": enquiry["text"]})

    result = check("--only", "2", "--least", "0", reads=[answer])

    assert result.exit_code == 1
    assert "Brochure was not asked for" in result.output
    assert "never have a line that nobody asked for" in result.output


def test_what_is_wrong_is_named(check):
    enquiry = load_enquiries()[0]
    answer = well_read(enquiry) | {"no_price": [], "asks_discount": "", "asks_date": ""}
    answer["lines"] = [answer["lines"][0] | {"quantity": 7}, answer["lines"][1]]

    result = check("--only", "1", reads=[answer])

    assert result.exit_code == 1
    for part in (
        "Logo should be 1, not 7",
        "Social media is missing",
        "no price: photos is missing",
        "asks for a lower price",
        "asks for a date",
    ):
        assert part in result.output, part
