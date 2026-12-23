"""S2-13 and S2-14: contacts, ledger, stock, orders and key numbers over the API."""

import re
import uuid

import pytest
from flask import Flask
from sqlalchemy import select

from app.core.history import Actor
from app.core.key_numbers import get_key_number
from app.extensions import db
from app.models import CompanyPack, Task
from app.packs.inventory import purchasing, sales
from app.packs.inventory.orders import Line
from app.services.company.templates import list_templates
from app.services.records import ledger
from app.services.records.contacts import create_contact
from conftest import csrf_headers, login, make_company, make_staff, make_user
from shop import DAY, USER, Shop, build_shop

COMPANY = "/api/v1/companies/{}"
WHEN = {"on": DAY, "actor": USER}


def read(client, company_id, path: str, status: int = 200) -> dict:
    response = client.get(COMPANY.format(company_id) + path)
    assert response.status_code == status, response.get_json()
    return response.get_json()


def company_paths(app: Flask, method: str = "GET") -> list[str]:
    """Every route below a company, with a made-up id and number for anything else in the URL."""
    prefix = "/api/v1/companies/<uuid:company_id>"
    return sorted(
        re.sub(
            r"<any\(([^,)]+)[^>]*>",
            r"\1",
            re.sub(
                r"<int:\w+>",
                "1",
                re.sub(r"<uuid:\w+>", str(uuid.uuid4()), rule.rule.removeprefix(prefix)),
            ),
        )
        for rule in app.url_map.iter_rules()
        if rule.rule.startswith(prefix) and method in rule.methods
    )


def every_page(client, company_id, path: str, key: str, limit: int) -> list[str]:
    seen, cursor = [], None
    while True:
        more = f"&cursor={cursor}" if cursor else ""
        page = read(client, company_id, f"{path}?limit={limit}{more}")
        assert len(page[key]) <= limit
        seen += [row["id"] for row in page[key]]
        cursor = page["next_cursor"]
        if cursor is None:
            return seen


@pytest.fixture
def busy_shop(app, owner_id) -> Shop:
    """Two sales, one purchase, an advance and some rent.

    The app context is closed again: an open one would share the login between requests.
    """
    company_id = make_company(app, owner_id)
    with app.app_context():
        shop = build_shop(company_id)
        shop.stock(shop.candle, "20")
        for quantity in (2, 3):
            order = sales.create_sales_order(
                company_id,
                customer_id=shop.customer,
                channel="whatsapp",
                lines=[Line(shop.candle, quantity)],
                **WHEN,
            )
            if quantity == 2:
                sales.deliver_sales_order(company_id, order.id, **WHEN)
            else:
                sales.take_advance(company_id, order.id, 30_000, **WHEN)
        purchasing.place_purchase_order(
            company_id, supplier_id=shop.supplier, lines=[Line(shop.wax, 5)], **WHEN
        )
        ledger.record_expense(
            company_id, 10_000, category="rent", description="Workshop rent", **WHEN
        )
        db.session.remove()
    return shop


# --- Isolation ----------------------------------------------------------------------------


def test_no_route_shows_another_company(app, client, busy_shop):
    paths = company_paths(app)
    assert {"/ledger", "/ledger/summary", "/contacts", "/overview", "/inventory/items"} < set(paths)
    make_user(app, "stranger@example.com")
    login(client, "stranger@example.com")

    for path in paths:
        error = read(client, busy_shop.company_id, path, status=404)["error"]
        assert error["code"] == "company_not_found", path


def test_no_route_changes_another_company(app, client, busy_shop):
    paths = company_paths(app, "POST")
    assert "/tasks" in paths
    make_user(app, "stranger@example.com")
    login(client, "stranger@example.com")

    for path in paths:
        url = COMPANY.format(busy_shop.company_id) + path
        response = client.post(url, json={}, headers=csrf_headers(client))
        assert response.status_code == 404, path
        assert response.get_json()["error"]["code"] == "company_not_found", path


def test_nobody_reads_without_logging_in(app, client, busy_shop):
    for path in company_paths(app):
        assert read(client, busy_shop.company_id, path, status=401), path


def test_the_lists_hold_only_this_companys_records(app, owner_client, owner_id, busy_shop):
    """The same owner has a second company; nothing leaks between the two."""
    second = make_company(app, owner_id, name="Second")

    assert read(owner_client, second, "/contacts")["contacts"] == []
    assert read(owner_client, second, "/ledger")["entries"] == []
    assert read(owner_client, second, "/inventory/items")["items"] == []
    assert read(owner_client, second, "/inventory/sales-orders")["sales_orders"] == []
    assert read(owner_client, second, "/inventory/purchase-orders")["purchase_orders"] == []
    item = read(owner_client, second, f"/inventory/items/{busy_shop.wax}/movements", status=404)
    assert item["error"]["code"] == "item_not_found"


# --- Contacts and ledger ------------------------------------------------------------------


def test_contacts_can_be_filtered(app, owner_client, busy_shop):
    with app.app_context():
        create_contact(
            busy_shop.company_id,
            kind="customer",
            name="Rangoli Gifts",
            extra={"is_regular": True},
            actor=Actor.system(),
        )

    customers = read(owner_client, busy_shop.company_id, "/contacts?kind=customer")["contacts"]

    assert [contact["name"] for contact in customers] == ["Meera", "Rangoli Gifts"]
    assert customers[1]["details"]["is_regular"] is True
    assert read(owner_client, busy_shop.company_id, "/contacts?status=paused")["contacts"] == []


def test_the_summary_matches_the_entries(owner_client, busy_shop):
    summary = read(owner_client, busy_shop.company_id, "/ledger/summary")

    assert summary == {
        "currency": "INR",
        "cash_minor": 20_000,  # 30,000 in advance, 10,000 of rent
        "held_minor": 30_000,
        "yours_minor": -10_000,
        "owed_to_you_minor": 90_000,
        "promised_minor": 90_000,
        "customers": [
            {"contact_id": str(busy_shop.customer), "name": "Meera", "owed_to_you_minor": 90_000}
        ],
    }
    entries = read(owner_client, busy_shop.company_id, "/ledger")["entries"]
    moved = {"income": 1, "expense": -1}
    cash = sum(moved.get(entry["kind"], 0) * entry["amount_minor"] for entry in entries)
    assert cash == summary["cash_minor"]


def test_entries_are_newest_first_and_can_be_filtered(owner_client, busy_shop):
    entries = read(owner_client, busy_shop.company_id, "/ledger")["entries"]

    assert entries[0]["description"] == "Workshop rent"
    assert entries[0]["contact_name"] is None
    (owed,) = read(owner_client, busy_shop.company_id, "/ledger?kind=receivable")["entries"]
    assert (owed["contact_name"], owed["amount_minor"]) == ("Meera", 90_000)
    mine = f"/ledger?contact_id={busy_shop.supplier}"
    (promised,) = read(owner_client, busy_shop.company_id, mine)["entries"]
    assert promised["kind"] == "commitment"


@pytest.mark.parametrize("limit", [1, 2, 3, 200])
@pytest.mark.parametrize(
    ("path", "key"),
    [
        ("/ledger", "entries"),
        ("/contacts", "contacts"),
        ("/inventory/items", "items"),
        ("/inventory/sales-orders", "sales_orders"),
        ("/inventory/purchase-orders", "purchase_orders"),
    ],
)
def test_paging_gives_every_record_exactly_once(owner_client, busy_shop, path, key, limit):
    """Everything here has the same date, so only the order of writing can break a tie."""
    whole = [row["id"] for row in read(owner_client, busy_shop.company_id, path)[key]]

    assert whole
    assert every_page(owner_client, busy_shop.company_id, path, key, limit) == whole


@pytest.mark.parametrize(
    "query", ["?limit=0", "?limit=201", "?kind=loan", "?cursor=nonsense", "?surprise=1"]
)
def test_a_wrong_query_is_refused_in_plain_words(owner_client, busy_shop, query):
    error = read(owner_client, busy_shop.company_id, f"/ledger{query}", status=422)["error"]

    assert error["message"]


# --- Stock and orders ---------------------------------------------------------------------


def test_items_orders_and_movements(owner_client, busy_shop):
    items = read(owner_client, busy_shop.company_id, "/inventory/items?kind=product")["items"]
    assert [(i["name"], i["on_hand"], i["unit"]) for i in items] == [
        ("Gift box", "0", "pcs"),
        ("Rose candle", "18", "pcs"),
    ]

    path = f"/inventory/items/{busy_shop.candle}/movements"
    movements = read(owner_client, busy_shop.company_id, path)["movements"]
    assert [(m["reason"], m["quantity"]) for m in movements] == [
        ("sale", "-2"),
        ("adjustment", "20"),
    ]

    orders = read(owner_client, busy_shop.company_id, "/inventory/sales-orders")["sales_orders"]
    assert [(o["status"], o["unpaid_minor"]) for o in orders] == [
        ("confirmed", 0),
        ("delivered", 90_000),
    ]
    (purchase,) = read(owner_client, busy_shop.company_id, "/inventory/purchase-orders")[
        "purchase_orders"
    ]
    assert (purchase["supplier_name"], purchase["unpaid_minor"]) == ("Deccan Wax", 90_000)


def test_a_company_without_the_pack_has_no_stock_routes(app, owner_client, owner_id):
    service = make_company(app, owner_id, template_key="generic_business")

    error = read(owner_client, service, "/inventory/items", status=404)["error"]

    assert error["code"] == "pack_not_used"
    (membership,) = owner_client.get("/api/v1/me").get_json()["memberships"]
    assert (membership["company_id"], membership["packs"]) == (str(service), [])


# --- Key numbers --------------------------------------------------------------------------


def test_every_key_number_in_every_template_can_be_calculated(app):
    with app.app_context():
        missing = [
            f"{template.key}: {key}"
            for template in list_templates()
            for key in template.overview.key_numbers
            if get_key_number(key) is None
        ]
    assert missing == []


def test_the_key_numbers_come_in_the_templates_order(app, owner_client, busy_shop):
    numbers = read(owner_client, busy_shop.company_id, "/overview")["key_numbers"]

    with app.app_context():
        template = next(t for t in list_templates() if t.key == "product_maker")
    assert [number["key"] for number in numbers] == template.overview.key_numbers
    assert numbers[0] == {
        "key": "cash_on_hand",
        "label": "Cash on hand",
        "unit": "money",
        "value": 20_000,
        "note": "₹300 of it is held for customers",
    }


@pytest.mark.parametrize("template_key", ["product_maker", "generic_business"])
def test_an_empty_company_shows_zeros_or_no_data(app, owner_client, owner_id, template_key):
    company_id = make_company(app, owner_id, template_key=template_key)

    numbers = read(owner_client, company_id, "/overview")["key_numbers"]

    assert numbers
    assert {n["key"]: n["value"] for n in numbers if n["value"]} == {}
    assert next(n for n in numbers if n["key"] == "cash_on_hand")["value"] is None


def test_unpaid_invoices_and_open_tasks(app, owner_client, owner_id):
    company_id = make_company(app, owner_id, template_key="generic_business")
    with app.app_context():
        client = create_contact(company_id, kind="client", name="Asha", actor=USER).id
        details = {"contact_id": client, "category": "sales", "description": "Lesson"} | WHEN
        bills = [
            ledger.record_receivable(company_id, amount, **details).id
            for amount in (50_000, 80_000, 10_000)
        ]
        ledger.receive_payment(company_id, bills[0], 50_000, description="Paid", **WHEN)
        ledger.receive_payment(company_id, bills[1], 30_000, description="Part", **WHEN)
        ledger.cancel_promise(company_id, bills[2], actor=USER)
        db.session.add_all(
            Task(
                company_id=company_id,
                type="check",
                title=status,
                status=status,
                created_by_kind="system",
                data_origin="generated",
            )
            for status in ("ready", "needs_help", "done", "cancelled")
        )
        db.session.commit()
        db.session.remove()

    numbers = read(owner_client, company_id, "/overview")["key_numbers"]
    found = {number["key"]: (number["value"], number["note"]) for number in numbers}

    assert found["unpaid_invoices"] == (1, "₹500 to collect")
    assert found["open_tasks"] == (2, "1 waiting for you")

    make_staff(app, company_id)
    staff = app.test_client()
    login(staff, "staff@example.com")
    numbers = read(staff, company_id, "/overview")["key_numbers"]
    found = {number["key"]: (number["value"], number["note"]) for number in numbers}
    assert found["unpaid_invoices"] == (1, None)
    assert found["open_tasks"] == (2, "1 waiting for you")


def test_staff_see_no_amounts_of_money(app, client, busy_shop):
    """D29 and sprint 12: the owner's orders and money are the owner's; staff see no amounts."""
    make_staff(app, busy_shop.company_id)
    login(client, "staff@example.com")

    for path in ("/ledger", "/ledger/summary"):
        error = read(client, busy_shop.company_id, path, status=403)["error"]
        assert error["message"] == "Only the company owner can do this."
    numbers = {n["key"]: n for n in read(client, busy_shop.company_id, "/overview")["key_numbers"]}
    assert numbers
    assert "cash_on_hand" not in numbers
    assert "₹" not in str(numbers)
    for path in ("/inventory/sales-orders", "/inventory/purchase-orders"):
        read(client, busy_shop.company_id, path, status=403)


def test_numbers_of_a_switched_off_pack_are_left_out(app, owner_client, busy_shop):
    with app.app_context():
        pack = db.session.scalar(
            select(CompanyPack).where(CompanyPack.company_id == busy_shop.company_id)
        )
        pack.enabled = False
        db.session.commit()
        db.session.remove()

    numbers = read(owner_client, busy_shop.company_id, "/overview")["key_numbers"]

    assert [number["key"] for number in numbers] == ["cash_on_hand"]
