"""S2-02: contacts and the extra fields a template defines for them."""

import uuid

import pytest

from app.core.errors import AppError, NotFoundError, ValidationFailedError
from app.core.history import Actor
from app.extensions import db
from app.models import AuditEntry, Company, Contact, Event
from app.services.records.contacts import (
    create_contact,
    get_contact,
    get_contact_for_order,
    list_contacts,
    set_contact_status,
    update_contact,
)
from conftest import make_company

USER = Actor(kind="user", id="1")


def add(company_id, name="Meera Nair", kind="customer", **details) -> Contact:
    return create_contact(company_id, kind=kind, name=name, actor=USER, **details)


def test_a_contact_keeps_its_details_and_history(company_id):
    contact = add(company_id, "  Meera Nair ", email="meera@example.com", phone=" ")

    assert (contact.name, contact.email, contact.phone) == ("Meera Nair", "meera@example.com", None)
    assert contact.status == "active"
    audit = db.session.query(AuditEntry).filter_by(action="contact.created").one()
    assert (audit.actor_id, audit.target_id) == ("1", str(contact.id))
    event = db.session.query(Event).filter_by(type="contact.created").one()
    assert event.payload["contact_id"] == str(contact.id)


def test_sample_companies_hold_only_generated_data(app, company_id, owner_id):
    real = make_company(app, owner_id, is_sample=False)

    assert add(company_id).data_origin == "generated"
    assert add(real).data_origin == "entered"


def test_template_fields_are_checked_and_stored(company_id):
    contact = add(company_id, extra={"is_regular": True, "credit_limit_minor": 500_000})

    assert contact.attributes == {"is_regular": True, "credit_limit_minor": 500_000}


@pytest.mark.parametrize(
    ("extra", "message"),
    [
        ({"is_regular": "yes"}, "Regular customer must be yes or no"),
        ({"credit_limit_minor": 10.5}, "Credit limit must be an amount"),
        ({"credit_limit_minor": True}, "Credit limit must be an amount"),
        ({"credit_limit_minor": -1}, "Credit limit must be an amount"),
        ({"shoe_size": 42}, "does not use this field"),
    ],
)
def test_wrong_or_unknown_extra_fields_are_refused_in_plain_words(company_id, extra, message):
    with pytest.raises(ValidationFailedError, match=message) as caught:
        add(company_id, extra=extra)

    assert caught.value.fields[0]["field"] == next(iter(extra))


def test_a_company_created_before_extra_fields_still_works(company_id):
    company = db.session.get(Company, company_id)
    company.settings = {k: v for k, v in company.settings.items() if k != "fields"}
    db.session.commit()

    assert add(company_id).attributes == {}
    with pytest.raises(ValidationFailedError, match="does not use this field"):
        add(company_id, extra={"is_regular": True})


def test_a_template_can_ask_for_lot_and_expiry(company_id):
    """Decision D20: no lot columns, but a template can define the fields."""
    from app.core.extra_fields import clean_extra_fields

    company = db.session.get(Company, company_id)
    company.settings = company.settings | {
        "fields": {
            "stock_receipt": [
                {"key": "lot_code", "label": "Lot", "type": "text"},
                {"key": "expires_on", "label": "Expiry date", "type": "date"},
            ]
        }
    }

    cleaned = clean_extra_fields(
        company, "stock_receipt", {"lot_code": " A-17 ", "expires_on": "2027-03-31"}
    )
    assert cleaned == {"lot_code": "A-17", "expires_on": "2027-03-31"}
    with pytest.raises(ValidationFailedError, match="Expiry date must be a date"):
        clean_extra_fields(company, "stock_receipt", {"expires_on": "next spring"})


def test_changing_details_keeps_the_other_extra_fields(company_id):
    contact = add(company_id, extra={"is_regular": True, "credit_limit_minor": 100})

    update_contact(
        company_id,
        contact.id,
        actor=USER,
        changes={"phone": "98450 00000"},
        extra={"credit_limit_minor": None},
    )

    assert contact.phone == "98450 00000"
    assert contact.attributes == {"is_regular": True}


@pytest.mark.parametrize(
    "changes", [{"name": " "}, {"name": "x" * 121}, {"kind": "supplier"}, {"status": "archived"}]
)
def test_changes_that_make_no_sense_are_refused(company_id, changes):
    contact = add(company_id)

    with pytest.raises(ValidationFailedError):
        update_contact(company_id, contact.id, actor=USER, changes=changes)


def test_a_contact_is_archived_never_deleted(company_id):
    contact = add(company_id)

    set_contact_status(company_id, contact.id, "archived", actor=USER)

    assert get_contact(company_id, contact.id).status == "archived"
    with pytest.raises(AppError, match="is archived, so new orders are not possible"):
        get_contact_for_order(company_id, contact.id, ("customer",))


def test_a_paused_supplier_takes_no_new_orders_until_active_again(company_id):
    supplier = add(company_id, "Deccan Wax", kind="supplier")
    set_contact_status(company_id, supplier.id, "paused", actor=USER)

    with pytest.raises(AppError, match="is paused"):
        get_contact_for_order(company_id, supplier.id, ("supplier",))

    set_contact_status(company_id, supplier.id, "active", actor=USER)
    assert get_contact_for_order(company_id, supplier.id, ("supplier",)) is supplier
    with pytest.raises(ValidationFailedError, match="is not a customer"):
        get_contact_for_order(company_id, supplier.id, ("customer",))


def test_another_companys_contact_is_not_found(app, company_id, owner_id):
    other = make_company(app, owner_id, name="Other")
    contact = add(company_id)

    for wrong_company, wrong_id in [(other, contact.id), (company_id, uuid.uuid4())]:
        with pytest.raises(NotFoundError):
            get_contact(wrong_company, wrong_id)


def test_paging_gives_every_contact_exactly_once(company_id):
    # Two contacts share a name, so the page break must not rely on the name alone
    names = ["Asha", "Bina", "Bina", "Chitra", "Devi"]
    for name in names:
        add(company_id, name)

    seen, cursor = [], None
    while True:
        page = list_contacts(company_id, cursor=cursor, limit=2)
        seen += page.items
        cursor = page.next_cursor
        if cursor is None:
            break

    assert [contact.name for contact in seen] == names
    assert len({contact.id for contact in seen}) == 5


@pytest.mark.parametrize("cursor", ["nonsense", "WzFd", "W10="])
def test_a_broken_page_link_is_refused(company_id, cursor):
    with pytest.raises(ValidationFailedError, match="no longer valid"):
        list_contacts(company_id, cursor=cursor)
