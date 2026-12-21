"""Sprint 23: the follow-up days, the budget line on Home, and use in the control room."""

from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import select
from talking import Browser
from test_use import call, members_of

from app.core.history import Actor
from app.extensions import db
from app.models.credits import CreditEntry
from app.models.history import AuditEntry
from app.models.org import Department
from app.packs.client_work.following_up import days_of
from app.services.accounts import app_settings, control_room
from app.services.work import budgets, credits
from conftest import make_company, make_staff


def test_the_owner_sets_after_how_many_days(app, ctx, owner_id):
    company = make_company(app, owner_id, template_key="software_firm")
    url = f"/api/v1/companies/{company}/client-work/follow-up-days"

    assert Browser(app).get(url).status_code == 200
    answer = Browser(app).put(url, {"days": 12})
    assert answer.status_code == 200, answer.get_json()
    assert answer.get_json() == {"days": 12}
    db.session.expire_all()
    assert days_of(company) == 12
    entry = db.session.scalar(
        select(AuditEntry).where(AuditEntry.action == "playbook.setting_changed")
    )
    assert entry.details["after"] == 12


def test_only_one_to_sixty_days_and_only_the_owner(app, ctx, owner_id):
    company = make_company(app, owner_id, template_key="software_firm")
    make_staff(app, company, email="staff@example.com")
    url = f"/api/v1/companies/{company}/client-work/follow-up-days"
    for days in (0, 61):
        assert Browser(app).put(url, {"days": days}).status_code == 422
    assert Browser(app, "staff@example.com").put(url, {"days": 5}).status_code in (403, 404)


def test_home_shows_the_budget_only_when_most_of_it_is_used(app, ctx, owner_id):
    company = make_company(app, owner_id)
    url = f"/api/v1/companies/{company}/overview"
    budgets.set_budget(company, 10, actor=Actor.system())
    app_settings.put("credits_on", True, by_id=owner_id)
    wallet = credits.wallet_of(owner_id)

    def spend(amount):
        db.session.add(
            CreditEntry(wallet_id=wallet.id, kind="booked", credits=-amount, company_id=company)
        )
        db.session.commit()

    spend(7)
    assert Browser(app).get(url).get_json()["budget"] is None
    spend(1)
    assert Browser(app).get(url).get_json()["budget"] == {"monthly_credits": 10, "spent": 8}


def test_the_control_room_counts_by_employee_and_department(app, ctx, owner_id):
    company = make_company(app, owner_id)
    first, second = members_of(company)[:2]
    now = datetime.now(UTC)
    call(company, first, now)
    call(company, first, now)
    call(company, second, now)

    found = control_room.company_use(company)

    assert found["by_employee"][0] == {
        "name": first.display_name,
        "department": db.session.get(Department, first.department_id).name,
        "calls": 2,
        "tokens": 240,
        "cost_micros": 0,
    }
    assert sum(row["calls"] for row in found["by_department"]) == 3
    assert "Test report" not in str(found)
