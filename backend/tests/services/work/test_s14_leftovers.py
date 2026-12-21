"""S14-18: what the first group left over: the wallet of an owner, and a post nobody has."""

from __future__ import annotations

from sqlalchemy import select
from test_people import add, owner_client, post

from app.extensions import db
from app.models.company import Membership
from app.models.credits import Wallet
from app.services.work import credits
from conftest import csrf_headers, login, make_company, make_user

BASE = "/api/v1"


def test_one_owner_with_two_companies_has_one_wallet(app, clean_db):
    owner = make_user(app)
    one, two = make_company(app, owner, name="One"), make_company(app, owner, name="Two")
    with app.app_context():
        assert credits.owner_of(one) == credits.owner_of(two) == owner
        first = credits.wallet_of(owner)
        assert credits.wallet_of(credits.owner_of(two)).id == first.id
        assert db.session.scalars(select(Wallet).where(Wallet.user_id == owner)).all() == [first]


def test_a_company_with_two_owners_is_paid_by_the_first(app, clean_db):
    first, second = make_user(app), make_user(app, "second@example.com")
    company = make_company(app, first)
    with app.app_context():
        db.session.add(Membership(company_id=company, user_id=second, role="owner"))
        db.session.commit()
        assert credits.owner_of(company) == first
        assert credits.wallet_of(first).id != credits.wallet_of(second).id


def test_the_owner_does_the_work_of_a_post_nobody_has_yet(app, clean_db):
    owner = make_user(app)
    company = make_company(app, owner)
    boss = owner_client(app)
    nobody = add(boss, company, name="Tester", title="Tester")
    task = post(boss, f"/companies/{company}/people/{nobody['id']}/work", {"title": "Try it"})
    assert task.status_code == 200
    body = task.get_json()
    assert body["by_owner"] is True and "start" in body["may"] and "hand_in" in body["may"]

    done = post(boss, f"/companies/{company}/person-work/{body['id']}/start")
    assert done.get_json()["status"] == "started"
    assert post(boss, f"/companies/{company}/person-work/{body['id']}/hand_in").status_code == 200
    assert post(boss, f"/companies/{company}/person-work/{body['id']}/accept").status_code == 200


def test_staff_cannot_do_the_work_of_a_post_nobody_has(app, clean_db):
    from conftest import make_staff

    owner = make_user(app)
    company = make_company(app, owner)
    make_staff(app, company)
    boss = owner_client(app)
    nobody = add(boss, company, name="Tester", title="Tester")
    work = post(boss, f"/companies/{company}/people/{nobody['id']}/work", {"title": "Try it"})
    staff = app.test_client()
    login(staff, "staff@example.com")

    answer = staff.post(
        f"{BASE}/companies/{company}/person-work/{work.get_json()['id']}/start",
        json={},
        headers=csrf_headers(staff),
    )
    assert answer.status_code == 403
