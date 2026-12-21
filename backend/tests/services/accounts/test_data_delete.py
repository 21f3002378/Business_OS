"""S15-05: the data of the owner: take it with you, or delete everything."""

from __future__ import annotations

import csv
import io
import zipfile

from sqlalchemy import func, select
from test_people import add, owner_client

from app.core.history import Actor
from app.extensions import db
from app.models.admin import AdminLog
from app.models.company import Company
from app.models.credits import CreditEntry
from app.scenarios.made_up import fill_company_with_records
from app.services.accounts import data_delete, data_export
from app.services.work import credits
from conftest import csrf_headers, login, make_company, make_staff, make_user

BASE = "/api/v1"


def filled(app, name="Diya Candles"):
    owner = make_user(app)
    company = make_company(app, owner, name=name)
    with app.app_context():
        fill_company_with_records(company, actor=Actor.system())
        db.session.commit()
    return owner, company


def rows_of(table, company_id) -> int:
    return db.session.scalar(
        select(func.count()).select_from(table).where(table.c.company_id == company_id)
    )


def test_every_table_with_a_company_is_written_or_has_a_reason(app, ctx):
    names = {table.name for table in data_export.company_tables()}
    written = {table.name for table in data_export.exported_tables()}
    assert names - written == set(data_export.SKIP)
    assert "ledger_entries" in written and "contacts" in written and "audit_log" in written


def test_the_zip_opens_and_every_file_reads_back(app, clean_db):
    owner, company = filled(app)
    client = owner_client(app)
    answer = client.get(f"{BASE}/companies/{company}/export")

    assert answer.status_code == 200 and answer.mimetype == "application/zip"
    with zipfile.ZipFile(io.BytesIO(answer.data)) as archive:
        names = archive.namelist()
        assert "companies.csv" in names and "README.txt" in names
        with app.app_context():
            for table in data_export.exported_tables():
                assert f"{table.name}.csv" in names
                text = archive.read(f"{table.name}.csv").decode("utf-8-sig")
                table_rows = list(csv.reader(io.StringIO(text)))
                assert table_rows[0] == [c.name for c in table.columns]
        ledger = list(
            csv.DictReader(io.StringIO(archive.read("ledger_entries.csv").decode("utf-8-sig")))
        )
        assert ledger and all(r["company_id"] == str(company) for r in ledger)


def test_the_export_holds_only_this_company_and_staff_cannot_take_it(app, clean_db):
    owner, company = filled(app)
    other_owner = make_user(app, "other@example.com")
    other = make_company(app, other_owner, name="Other Co")
    make_staff(app, company)
    staff = app.test_client()
    login(staff, "staff@example.com")
    assert staff.get(f"{BASE}/companies/{company}/export").status_code == 403
    mine = owner_client(app).get(f"{BASE}/companies/{company}/export")
    with zipfile.ZipFile(io.BytesIO(mine.data)) as archive:
        assert str(other) not in "".join(
            archive.read(n).decode("utf-8-sig") for n in archive.namelist()
        )


def test_deleting_needs_the_name_and_leaves_no_row_of_this_company(app, clean_db):
    owner, company = filled(app)
    other_owner = make_user(app, "other@example.com")
    other = make_company(app, other_owner, name="Other Co")
    with app.app_context():
        fill_company_with_records(other, actor=Actor.system())
        db.session.commit()
        before_other = {t.name: rows_of(t, other) for t in data_export.company_tables()}
    client = owner_client(app)

    wrong = client.post(
        f"{BASE}/companies/{company}/delete-everything",
        json={"name": "diya"},
        headers=csrf_headers(client),
    )
    assert wrong.status_code == 422
    done = client.post(
        f"{BASE}/companies/{company}/delete-everything",
        json={"name": "Diya Candles"},
        headers=csrf_headers(client),
    )
    assert done.status_code == 200 and done.get_json()["rows"] > 100

    with app.app_context():
        assert db.session.get(Company, company) is None
        for table in data_export.company_tables():
            assert rows_of(table, company) == 0, table.name
        # The other company is untouched
        assert {t.name: rows_of(t, other) for t in data_export.company_tables()} == before_other
        log = db.session.scalars(
            select(AdminLog).where(AdminLog.action == data_delete.ACTION)
        ).one()
        assert log.details["total"] == done.get_json()["rows"]
        assert "Diya" not in str(log.details) and "Diya" not in str(log.target_id)
    assert client.get(f"{BASE}/companies/{company}").status_code == 404


def test_the_book_of_credits_stays_without_the_company(app, clean_db):
    owner, company = filled(app)
    with app.app_context():
        wallet = credits.wallet_of(owner)
        db.session.add(
            CreditEntry(wallet_id=wallet.id, kind="booked", credits=-5, company_id=company)
        )
        db.session.commit()
        kept = db.session.scalar(select(func.count()).select_from(CreditEntry))
    client = owner_client(app)
    client.post(
        f"{BASE}/companies/{company}/delete-everything",
        json={"name": "Diya Candles"},
        headers=csrf_headers(client),
    )
    with app.app_context():
        assert db.session.scalar(select(func.count()).select_from(CreditEntry)) == kept
        assert (
            db.session.scalar(
                select(func.count())
                .select_from(CreditEntry)
                .where(CreditEntry.company_id.isnot(None))
            )
            == 0
        )


def test_staff_cannot_delete(app, clean_db):
    owner, company = filled(app)
    make_staff(app, company)
    staff = app.test_client()
    login(staff, "staff@example.com")
    answer = staff.post(
        f"{BASE}/companies/{company}/delete-everything",
        json={"name": "Diya Candles"},
        headers=csrf_headers(staff),
    )
    assert answer.status_code == 403
    assert add  # (shared helper of the people tests)
