"""What a staff login can read: no amounts, no phone numbers, no e-mails, no costs (sprint 12).

The test walks every GET route of the app as staff, with ids of a small real company in
the place of the ids in the address, and looks at everything that comes back.
"""

from __future__ import annotations

import re

import pytest
from sqlalchemy import select

from app.extensions import db
from app.models.org import Member
from app.services.records.contacts import update_contact
from conftest import login, make_company, make_staff, make_user
from shop import USER, build_shop

# What a staff login may see of an amount: the price of something for sale (D46)
ALLOWED_KEYS = {"sale_price_minor"}
SECRET_KEYS = re.compile(r"(_minor$|^phone$|^email$|^cost|_cost|^amount|_micros$|price)")
MONEY_TEXT = re.compile(r"₹|\brupee", re.IGNORECASE)
# Routes that are not about the company's own money or people's contact details
SKIP_PATH = ("/auth/", "/docs", "/openapi", "/apidoc", "/health", "/me")


def leaks(value, path="$"):
    found = []
    if isinstance(value, dict):
        for key, inner in value.items():
            if (
                key not in ALLOWED_KEYS
                and SECRET_KEYS.search(str(key))
                and inner not in (None, [], {})
            ):
                found.append(f"{path}.{key}")
            found += leaks(inner, f"{path}.{key}")
    elif isinstance(value, list):
        for index, inner in enumerate(value):
            found += leaks(inner, f"{path}[{index}]")
    elif isinstance(value, str) and MONEY_TEXT.search(value):
        found.append(f"{path} = {value[:60]!r}")
    return found


@pytest.fixture
def staff_walk(app, clean_db):
    owner = make_user(app)
    company_id = make_company(app, owner)
    with app.app_context():
        shop = build_shop(company_id)
        update_contact(
            company_id,
            shop.supplier,
            changes={"phone": "+91 98765 43210", "email": "wax@example.com"},
            actor=USER,
        )
        update_contact(
            company_id,
            shop.customer,
            changes={"phone": "+91 91234 56789", "email": "meera@example.com"},
            actor=USER,
        )
        members = [str(m) for m in db.session.scalars(select(Member.id)).all()]
        db.session.remove()
    make_staff(app, company_id)
    pool = [str(each) for each in vars(shop).values()] + members
    return company_id, pool


def test_staff_reads_no_amounts_phones_or_costs(app, staff_walk):
    company_id, pool = staff_walk
    client = app.test_client()
    login(client, "staff@example.com")
    owner = app.test_client()
    login(owner)
    seen_routes = 0
    problems: list[str] = []
    for rule in app.url_map.iter_rules():
        if "GET" not in rule.methods or not str(rule.rule).startswith("/api/v1/companies/<"):
            continue
        if any(part in rule.rule for part in SKIP_PATH):
            continue
        variables = [arg for arg in rule.arguments if arg != "company_id"]
        urls = []
        if not variables:
            urls = [rule.rule.replace("<uuid:company_id>", str(company_id))]
        else:
            # Try the ids of the company in the other places, one by one
            for each in pool:
                url = rule.rule.replace("<uuid:company_id>", str(company_id))
                for arg in variables:
                    url = re.sub(rf"<[^>]*{arg}>", each, url)
                urls.append(url)
        for url in urls:
            response = client.get(url)
            seen_routes += 1
            if response.status_code != 200 or not response.is_json:
                continue
            for where in leaks(response.get_json()):
                problems.append(f"{url} {where}")
    assert seen_routes > 20
    assert "\n".join(sorted(set(problems))) == ""
