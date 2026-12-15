"""S16-08: the Team page's API. Owner only; another company is not found."""

import pytest
from sqlalchemy import select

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
    from app.services import posts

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
