"""Tara's weekly numbers carry charts, made by code alone (sprint 44, S44-12)."""

from datetime import timedelta

import pytest
from analysis_data import add_job, tara_passes_her_exam
from sqlalchemy import select
from studio import TODAY

from app.core.history import Actor
from app.engine.execution import execute_task
from app.engine.gateway.adapters.fake import FakeAdapter
from app.extensions import db
from app.models.analysis import AnalysisResult
from app.services.company import posts
from app.services.work import tasks


@pytest.fixture(autouse=True)
def passed(monkeypatch):
    tara_passes_her_exam(monkeypatch)


def run_weekly(company_id, owner_id):
    actor = Actor(kind="user", id=str(owner_id))
    member = posts.add_ai_post(company_id, "analyst", name=None, actor=actor)
    task, _ = tasks.create_task(
        company_id, type="an.weekly_numbers", title="Numbers", member=member, actor=actor
    )
    db.session.commit()
    assert execute_task(task.id) == "done"
    db.session.expire_all()
    return tasks.get_task(company_id, task.id).result


def test_weekly_numbers_keep_charts_for_the_companys_packs(studio, owner_id, sent_jobs):
    company_id = studio.company_id
    for service, hours in (("Logo", 4), ("Poster", 2)):
        add_job(
            company_id,
            lines={service: (1, 8_000_00)},
            asked=TODAY - timedelta(days=30),
            delivered=TODAY - timedelta(days=20),
            hours=hours,
        )
    result = run_weekly(company_id, owner_id)
    titles = [each["title"] for each in result["charts"]]
    assert "Which service earns most per hour?" in titles
    assert len(result["charts"]) <= 3
    rows = db.session.scalars(select(AnalysisResult)).all()
    assert {each.asked_by for each in rows} == {"schedule"}
    assert len(rows) == len(result["charts"])
    chart = next(each for each in result["charts"] if "per hour" in each["title"])
    assert chart["chart"]["type"] == "bar" and chart["sentences"]


def test_weekly_numbers_make_no_extra_model_call(studio, owner_id, sent_jobs, monkeypatch):
    calls = []
    monkeypatch.setattr(
        FakeAdapter, "script", staticmethod(lambda request, route: calls.append(1) or {})
    )
    from app.workforce import money_report

    monkeypatch.setattr(
        "app.workforce.analyst.run_money_report", lambda context: {"headline": "x", "days": 7}
    )
    assert money_report  # the report itself is not what is measured here
    result = run_weekly(studio.company_id, owner_id)
    assert calls == []
    assert result["charts"] == []


def test_a_company_with_nothing_to_chart_has_no_charts(studio, owner_id, sent_jobs):
    assert run_weekly(studio.company_id, owner_id)["charts"] == []
