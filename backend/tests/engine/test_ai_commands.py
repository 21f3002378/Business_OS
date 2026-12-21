"""S3-19: check-models and check-inventory-report, here with the stand-in model.

The real check is run by hand. These tests prove that it can fail.
"""

import pytest

from app.engine.gateway.adapters.fake import FakeAdapter, fill
from app.engine.gateway.types import Transient
from conftest import make_company


@pytest.fixture
def run(app):
    return lambda *args: app.test_cli_runner().invoke(args=list(args))


def say(monkeypatch, script):
    monkeypatch.setattr(FakeAdapter, "script", staticmethod(script))


def test_every_route_is_asked_and_the_answers_are_read(run, monkeypatch):
    say(monkeypatch, lambda request, route: {"red_blocks": 12})

    result = run("check-models")

    assert result.exit_code == 0, result.output
    assert result.output.count("OK") == 4
    assert "reasoning  1. fake-large" in result.output


def test_a_wrong_or_missing_answer_fails_the_check(run, monkeypatch):
    def script(request, route):
        if route.model == "fake-small":
            raise Transient("busy")
        return {"red_blocks": 5}

    say(monkeypatch, script)

    result = run("check-models")

    assert result.exit_code == 1
    assert "WRONG ANSWER {'red_blocks': 5}" in result.output
    assert "Transient: busy" in result.output
    assert "4 of the models did not answer" in result.output


def test_right_reports_pass(run, shop):
    result = run("check-inventory-report", "--runs", "2")

    assert result.exit_code == 0, result.output
    assert "2 of 2 reports are right. 4 calls" in result.output
    assert "answered by fake-large" in result.output


def test_a_report_with_wrong_numbers_does_not_pass(run, shop, monkeypatch):
    def lie(request, route):
        return fill(request.output_schema) | {"headline": "Something lasts 99 days."}

    say(monkeypatch, lie)

    result = run("check-inventory-report", "--runs", "1")

    assert result.exit_code == 1
    assert "PLAIN WORDS" in result.output
    assert "0 of 1 reports are right" in result.output


def test_a_model_that_is_away_does_not_pass(run, shop, monkeypatch):
    def away(request, route):
        raise Transient("busy")

    say(monkeypatch, away)

    result = run("check-inventory-report", "--runs", "1")

    assert result.exit_code == 1
    assert "NO REPORT (retry_scheduled)" in result.output


def test_a_real_company_is_never_used_for_the_check(app, run, owner_id):
    real = make_company(app, owner_id, is_sample=False)

    for args in ([], ["--company", str(real)]):
        result = run("check-inventory-report", *args)
        assert result.exit_code == 1
        assert "No sample company has a working Inventory Manager" in result.output
