"""S30-07: wishes that nobody can do yet, on one list, for the owner and for the control room."""

import pytest
from test_admin import BASE, open_room, room  # noqa: F401  (the fixture is used by name)

from app.core.history import Actor
from app.extensions import db
from app.models.company import Company
from app.services.talk import wishes
from conftest import make_company

SYSTEM = Actor.system()


def test_a_wish_is_written_short_and_once(company_id):
    wishes.note(company_id, ["video editing", "Video Editing", "x" * 200, "  "], actor=SYSTEM)

    found = wishes.recent(company_id)
    assert [each["text"] for each in found] == ["video editing", "x" * 80]
    assert found[0]["on"]


def test_names_of_contacts_are_hidden(company_id):
    from app.services.records.contacts import create_contact

    create_contact(company_id, kind="customer", name="Meera Kapoor", actor=SYSTEM)
    wishes.note(company_id, ["call Meera Kapoor every day", "mail me at a@b.com"], actor=SYSTEM)

    shown = " ".join(each["text"] for each in wishes.recent(company_id))
    assert "Meera" not in shown and "a@b.com" not in shown


def test_the_control_room_counts_each_company_once(app, room):  # noqa: F811
    with app.app_context():
        _counts_each_company_once(app, room)


def _counts_each_company_once(app, room):  # noqa: F811
    company_id = room["company"]
    other = make_company(app, room["owner"])
    wishes.note(company_id, ["video editing", "video editing"], actor=SYSTEM)
    wishes.note(company_id, ["Video editing"], actor=SYSTEM)
    wishes.note(other, ["video editing", "pack the parcels"], actor=SYSTEM)
    db.session.get(Company, other).is_sample = True
    db.session.commit()

    rows = wishes.across_companies()
    first = rows[0]
    assert first["text"].casefold() == "video editing"
    assert first["companies"] == 2 and first["samples"] >= 1
    assert {"text", "companies", "samples", "last"} == set(first)


def test_only_an_admin_sees_the_list(app, room):  # noqa: F811
    client, _ = open_room(app, room)
    assert client.get(f"{BASE}/admin/wishes").status_code == 200

    from test_admin import client_of

    assert client_of(app, "owner@example.com").get(f"{BASE}/admin/wishes").status_code == 404
    assert pytest


def test_the_team_card_writes_down_only_wishes_that_the_owner_wrote(company_id):
    from types import SimpleNamespace

    from app.models.org import Member
    from app.workforce.talk import _note_wishes

    head = db.session.scalars(
        db.select(Member).where(Member.company_id == company_id, Member.kind == "ai")
    ).first()
    ask = SimpleNamespace(
        company=SimpleNamespace(id=company_id),
        head=head,
        question="I need somebody for video editing and for sending parcels abroad",
    )

    _note_wishes(ask, ["video editing", "a rocket launch", 7, ""])

    assert [each["text"] for each in wishes.recent(company_id)] == ["video editing"]
