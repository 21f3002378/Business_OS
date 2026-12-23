"""Sprint 25: the Analyst's numbers of the week come from the records."""

from __future__ import annotations

import pytest
from analysis_data import tara_passes_her_exam

from app.core.errors import AppError
from app.core.history import Actor
from app.engine.execution import execute_task
from app.extensions import db
from app.services.company import posts
from app.services.work import tasks
from conftest import make_company


def test_the_analyst_is_a_post_of_every_business_and_works_on_mondays(app, ctx, owner_id):
    company = make_company(app, owner_id)
    post = posts.get_post(company, "analyst")
    assert post.holder is None and not post.person_only
    assert "Every Monday at 9:00" in post.works
    assert post.credits_a_month >= 8


def test_the_report_is_added_up_by_code(app, ctx, owner_id, sent_jobs, monkeypatch):
    tara_passes_her_exam(monkeypatch)
    company = make_company(app, owner_id)
    actor = Actor(kind="user", id=str(owner_id))
    member = posts.add_ai_post(company, "analyst", name=None, actor=actor)
    task, _ = tasks.create_task(
        company, type="an.weekly_numbers", title="Numbers of the week", member=member, actor=actor
    )
    db.session.commit()
    assert execute_task(task.id) == "done"
    db.session.expire_all()
    result = tasks.get_task(company, task.id).result
    assert result["headline"]
    assert result["days"] == 7
    assert isinstance(result["key_numbers"], list)


@pytest.mark.parametrize(
    "key",
    [
        "marketing_lead",
        "social_writer",
        "support_person",
        "delivery_person",
        "hr_person",
        "accountant",
    ],
)
def test_the_new_person_posts_can_never_be_ai(app, ctx, owner_id, key):
    company = make_company(app, owner_id)
    with pytest.raises(AppError) as error:
        posts.add_ai_post(company, key, name=None, actor=Actor(kind="user", id=str(owner_id)))
    assert error.value.code == "post_person_only"
