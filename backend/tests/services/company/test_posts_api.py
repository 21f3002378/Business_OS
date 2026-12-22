"""S16-08: the Team page's API. Owner only; another company is not found."""

import pytest
from sqlalchemy import select

from app.engine.catalog.paths import catalog_dir
from app.extensions import db
from app.models.history import AuditEntry
from conftest import csrf_headers, login, make_company, make_staff, make_user


def call(client, company_id, method, path="", body=None):
    response = client.open(
        f"/api/v1/companies/{company_id}/posts{path}",
        method=method,
        json=body,
        headers=csrf_headers(client),
    )
    return response.status_code, response.get_json()


def test_the_owner_sees_the_posts_and_changes_them(app, client, owner_id):
    company_id = make_company(app, owner_id)
    login(client)

    status, body = call(client, company_id, "GET")
    assert status == 200
    assert {post["key"] for post in body["posts"]} >= {"ceo", "finance_manager"}

    assert call(client, company_id, "POST", "/finance_manager/remove")[0] == 200
    status, body = call(client, company_id, "POST", "/finance_manager/ai", {"name": "Meera"})
    assert status == 200 and body["holder_name"] == "Meera"
    # The same post twice
    assert call(client, company_id, "POST", "/finance_manager/ai", {})[0] == 409

    with app.app_context():
        actions = set(db.session.scalars(select(AuditEntry.action)))
        assert {"post.added", "post.removed"} <= actions


def test_staff_cannot_change_the_team(app, client, owner_id):
    company_id = make_company(app, owner_id)
    make_staff(app, company_id)
    login(client, "staff@example.com")

    assert call(client, company_id, "POST", "/finance_manager/remove")[0] == 403


def test_another_company_is_not_found(app, client, owner_id):
    company_id = make_company(app, owner_id)
    make_user(app, "other@example.com")
    login(client, "other@example.com")

    assert call(client, company_id, "GET")[0] == 404


def test_a_developer_post_refuses_an_ai_employee(app, ctx, owner_id):
    from app.core.errors import AppError
    from app.core.history import Actor
    from app.services.company import posts

    company_id = make_company(app, owner_id, name="Code", template_key="software_firm")

    listed = {post.key: post for post in posts.catalogue(company_id)}
    assert listed["tester"].person_only
    assert listed["tester"].holder is None
    assert listed["tester"].does

    with pytest.raises(AppError) as error:
        posts.add_ai_post(
            company_id, "tester", name=None, actor=Actor(kind="user", id=str(owner_id))
        )
    assert error.value.code == "post_person_only"

    person = posts.mark_person(
        company_id, "tester", name="Dev", actor=Actor(kind="user", id=str(owner_id))
    )
    assert person.kind == "human"


def test_a_card_says_what_the_post_may_use_and_when_it_works(app, client, owner_id):
    company_id = make_company(app, owner_id)
    login(client)

    _, body = call(client, company_id, "GET")
    cards = {post["key"]: post for post in body["posts"]}
    finance = cards["finance_manager"]
    assert finance["may_use"] and finance["works"]
    assert "fin_" not in " ".join(finance["may_use"])


def test_every_tool_of_a_job_has_words():
    import glob
    import json

    from app.services.company.posts import _tool_words

    used = set()
    for path in glob.glob(str(catalog_dir("agents") / "*.json")):
        with open(path, encoding="utf-8") as file:
            used |= set(json.load(file).get("tools", []))
    assert used - set(_tool_words()) == set()


def test_an_added_ai_employee_starts_on_probation(app, ctx, owner_id):
    from app.core.history import Actor
    from app.services.company import posts

    company_id = make_company(app, owner_id)
    actor = Actor(kind="user", id=str(owner_id))
    posts.remove_post(company_id, "finance_manager", actor=actor)
    member = posts.add_ai_post(company_id, "finance_manager", name="Meera", actor=actor)
    assert member.status == "probation"


def test_trying_a_post_first_adds_nobody_and_asks_nothing(app, ctx, owner_id, sent_jobs):
    from app.engine.execution import execute_task
    from app.models.control import Approval
    from app.models.org import Member
    from app.services.company import posts
    from app.services.work.tasks import get_task

    company_id = make_company(app, owner_id)
    from app.core.history import Actor

    actor = Actor(kind="user", id=str(owner_id))
    posts.remove_post(company_id, "finance_manager", actor=actor)
    before = len(db.session.scalars(select(Member.id)).all())

    task_id = posts.practice(company_id, "finance_manager", actor=actor)
    db.session.commit()
    assert execute_task(task_id) == "done"

    db.session.expire_all()
    assert get_task(company_id, task_id).result["practice"]
    assert len(db.session.scalars(select(Member.id)).all()) == before
    assert db.session.scalars(select(Approval.id)).all() == []


def test_a_persons_post_cannot_be_tried(app, client, owner_id):
    company_id = make_company(app, owner_id, name="Code", template_key="software_firm")
    login(client)
    status, body = call(client, company_id, "POST", "/tester/practice", {})
    assert status == 422 and body["error"]["code"] == "post_person_only"
