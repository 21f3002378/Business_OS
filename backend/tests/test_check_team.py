"""Sprint 25: check-team, here with the stand-in model. It can fail, and adds nobody."""

import pytest

from app.cli.team import catalog_of, load_cases
from app.engine.gateway.adapters.fake import FakeAdapter


def test_every_case_asks_only_for_posts_its_business_can_have(ctx):
    cases = load_cases()
    assert len(cases) == 20
    for case in cases:
        assert set(case["must"]) <= set(catalog_of(case["line"])), case["key"]


@pytest.fixture
def check(app, owner_id, company_id, sent_jobs, monkeypatch):
    def run(choose):
        answers = iter(load_cases())
        monkeypatch.setattr(
            FakeAdapter,
            "script",
            staticmethod(lambda request, route: {"posts": choose(next(answers)), "other_jobs": []}),
        )
        return app.test_cli_runner().invoke(args=["check-team"])

    return run


def test_a_model_that_chooses_well_passes(check):
    result = check(lambda case: case["must"])
    assert result.exit_code == 0, result.output
    assert "20 of 20 goals right" in result.output


def test_a_model_that_chooses_nothing_fails(check):
    result = check(lambda case: [])
    assert result.exit_code != 0
    assert "Not good enough" in result.output
