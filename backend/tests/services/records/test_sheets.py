# ruff: noqa: E501
"""Sheets in: a CSV or Excel file becomes a dataset (sprint 44, S44-06)."""

import base64
import csv
import io
import uuid
import zipfile
from datetime import date

import openpyxl
import pytest

from app.core.errors import ValidationFailedError
from app.core.history import Actor
from app.engine.tools.analysis import datasets as sets
from app.extensions import db
from app.models.analysis import AnalysisSheet
from app.services.records import sheets
from conftest import csrf_headers, login, make_staff, make_user

ROWS = [
    ["Day", "Place", "Visitors", "Sales in ₹"],
    ["20/01/2026", "Pune", "120", "12,500"],
    ["21/01/2026", "Pune", "80", "9,000"],
    ["22/01/2026", "Nashik", "200", "1,20,000"],
]


def csv_file(rows=ROWS, delimiter=","):
    out = io.StringIO()
    csv.writer(out, delimiter=delimiter).writerows(rows)
    return out.getvalue().encode("utf-8")


def xlsx_file(rows=ROWS, sheet="Days"):
    book = openpyxl.Workbook()
    book.active.title = sheet
    for row in rows:
        book.active.append(row)
    out = io.BytesIO()
    book.save(out)
    return out.getvalue()


def user(owner_id):
    return Actor(kind="user", id=str(owner_id))


def kinds(found):
    return {c.key: c.kind for c in found.columns}


def test_csv_and_xlsx_give_the_same_columns_and_kinds(ctx, company_id):
    from_csv = sheets.look(company_id, "days.csv", csv_file())
    from_xlsx = sheets.look(company_id, "days.xlsx", xlsx_file())
    assert (
        kinds(from_csv)
        == kinds(from_xlsx)
        == {
            "day": "date",
            "place": "list",
            "visitors": "number",
            "sales_in": "money",
        }
    )
    assert from_csv.row_count == 3 and len(from_csv.rows) == 3
    assert from_xlsx.sheet == "Days" and from_xlsx.sheet_names == ["Days"]
    assert set(from_csv.columns[1].allowed) >= {"text", "list", "contact"}
    assert "number" not in from_csv.columns[1].allowed


def test_a_semicolon_csv_and_an_excel_date_are_read(ctx, company_id):
    found = sheets.look(company_id, "d.csv", csv_file(delimiter=";"))
    assert [c.label for c in found.columns] == ["Day", "Place", "Visitors", "Sales in ₹"]
    book = [["Day", "Visitors"], [date(2026, 1, 2), 5], [date(2026, 1, 3), 7]]
    dated = sheets.look(company_id, "d.xlsx", xlsx_file(book))
    assert kinds(dated) == {"day": "date", "visitors": "number"}
    assert dated.rows[0][0] == "2026-01-02"


def test_look_saves_nothing_and_save_reads_the_file_again(ctx, company_id, owner_id):
    sheets.look(company_id, "days.csv", csv_file())
    assert db.session.query(AnalysisSheet).count() == 0
    saved = sheets.save(
        company_id,
        "days.csv",
        csv_file(),
        sheet=None,
        kinds=None,
        name="Market days",
        actor=user(owner_id),
    )
    assert saved.seq and saved.row_count == 3 and saved.state == "active"
    # Dates are kept as days, money in paise, numbers as numbers
    assert saved.rows[0] == ["2026-01-20", "Pune", 120.0, 1_250_000]
    assert saved.rows[2][3] == 12_000_000
    key = sheets.sheet_key(saved.seq)
    assert key in {each.doc.key for each in sets.datasets_for(company_id)}
    frame = sets.read_dataset(company_id, key)
    assert list(frame["sales_in"]) == [1_250_000, 900_000, 12_000_000]
    cut = sets.read_dataset(company_id, key, date(2026, 1, 21), None)
    assert len(cut) == 2


def test_the_owner_may_change_a_kind_only_to_one_the_values_allow(ctx, company_id, owner_id):
    saved = sheets.save(
        company_id,
        "days.csv",
        csv_file(),
        sheet=None,
        kinds={"visitors": "hours"},
        name="Days",
        actor=user(owner_id),
    )
    assert {c["key"]: c["kind"] for c in saved.columns}["visitors"] == "hours"
    with pytest.raises(ValidationFailedError):
        sheets.save(
            company_id,
            "days.csv",
            csv_file(),
            sheet=None,
            kinds={"place": "number"},
            name="D",
            actor=user(owner_id),
        )
    with pytest.raises(ValidationFailedError):
        sheets.save(
            company_id,
            "days.csv",
            csv_file(),
            sheet=None,
            kinds=None,
            name="  ",
            actor=user(owner_id),
        )


def test_a_formula_is_never_run_and_an_unsaved_one_is_said(ctx, company_id):
    book = openpyxl.Workbook()
    book.active.append(["Day", "Sales"])
    book.active.append(["20/01/2026", 100])
    book.active.append(["21/01/2026", "=SUM(B2:B2)*1000"])
    out = io.BytesIO()
    book.save(out)
    found = sheets.look(company_id, "f.xlsx", out.getvalue())
    # openpyxl wrote no saved value for the formula: its cell is empty, and the owner is told
    assert any("formulas that were never saved" in each for each in found.problems)
    assert found.rows[1][1] is None
    assert "1000" not in str(found.rows)


def test_a_zip_that_unpacks_too_large_is_refused(ctx, company_id, monkeypatch):
    content = xlsx_file()
    monkeypatch.setitem(sheets.limits(), "most_unpacked_bytes", 100)
    with pytest.raises(ValidationFailedError, match="too big when it is opened"):
        sheets.look(company_id, "big.xlsx", content)
    # A zip made to claim a huge unpacked size
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("xl/worksheets/sheet1.xml", "0" * 1_000_000)
    monkeypatch.setitem(sheets.limits(), "most_unpacked_bytes", 10_000)
    with pytest.raises(ValidationFailedError):
        sheets.look(company_id, "bomb.xlsx", out.getvalue())


def test_rows_columns_and_cells_over_the_limits(ctx, company_id, monkeypatch):
    monkeypatch.setitem(sheets.limits(), "most_rows", 3)
    with pytest.raises(ValidationFailedError, match="more than 3 rows"):
        sheets.look(company_id, "d.csv", csv_file([["a", "b"], *[["1", "2"]] * 4]))
    monkeypatch.setitem(sheets.limits(), "most_rows", 5000)
    monkeypatch.setitem(sheets.limits(), "most_columns", 2)
    with pytest.raises(ValidationFailedError, match="more than 2 columns"):
        sheets.look(company_id, "d.csv", csv_file([["a", "b", "c"], ["1", "2", "3"]]))
    monkeypatch.setitem(sheets.limits(), "most_columns", 30)
    monkeypatch.setitem(sheets.limits(), "most_cell_chars", 5)
    found = sheets.look(company_id, "d.csv", csv_file([["name", "n"], ["abcdefghij", "1"]]))
    assert found.rows[0][0] == "abcde"
    assert any("were cut" in each for each in found.problems)
    monkeypatch.setitem(sheets.limits(), "most_bytes", 10)
    with pytest.raises(ValidationFailedError, match="too big"):
        sheets.look(company_id, "d.csv", csv_file())


def test_a_total_row_at_the_end_is_left_out(ctx, company_id):
    rows = [*ROWS, ["Total", "", "400", "1,41,500"]]
    found = sheets.look(company_id, "d.csv", csv_file(rows))
    assert found.row_count == 3
    assert any("is a total" in each for each in found.problems)


def test_a_title_above_the_table_is_skipped(ctx, company_id):
    rows = [["Market report"], [], *ROWS]
    assert sheets.look(company_id, "d.csv", csv_file(rows)).row_count == 3


def test_indian_commas_and_day_first_dates():
    assert sheets._as_number("1,20,000") == 120000.0
    assert sheets._as_number("₹ 45.50") == 45.5
    assert sheets._as_number("abc") is None
    assert sheets._as_date("03/04/2026") == date(2026, 4, 3)
    assert sheets._as_date("3 Apr 2026") == date(2026, 4, 3)
    assert sheets._as_date("2026-04-03") == date(2026, 4, 3)


def test_old_excel_and_macro_files_are_refused(ctx, company_id):
    for name in ("old.xls", "macro.xlsm"):
        with pytest.raises(ValidationFailedError, match="Old Excel"):
            sheets.look(company_id, name, b"x")
    with pytest.raises(ValidationFailedError, match="not an Excel"):
        sheets.look(company_id, "x.pdf", b"x")
    with pytest.raises(ValidationFailedError):
        sheets.look(company_id, "broken.xlsx", b"not a zip")


def test_archived_sheet_is_no_dataset_and_the_row_stays(ctx, company_id, owner_id):
    saved = sheets.save(
        company_id, "d.csv", csv_file(), sheet=None, kinds=None, name="Days", actor=user(owner_id)
    )
    key = sheets.sheet_key(saved.seq)
    sheets.archive(company_id, saved.id, actor=user(owner_id))
    assert key not in {each.doc.key for each in sets.datasets_for(company_id)}
    assert db.session.get(AnalysisSheet, saved.id).state == "archived"
    assert len(sheets.list_sheets(company_id)) == 1
    assert sheets.list_sheets(company_id, active_only=True) == []


def test_only_twenty_active_sheets(ctx, company_id, owner_id, monkeypatch):
    monkeypatch.setitem(sheets.limits(), "most_sheets", 1)
    sheets.save(
        company_id, "d.csv", csv_file(), sheet=None, kinds=None, name="A", actor=user(owner_id)
    )
    from app.core.errors import AppError

    with pytest.raises(AppError, match="sheets already"):
        sheets.save(
            company_id, "d.csv", csv_file(), sheet=None, kinds=None, name="B", actor=user(owner_id)
        )


# --- Routes ----------------------------------------------------------------------------------


def body(content, **more):
    return {"file_name": "days.csv", "content_base64": base64.b64encode(content).decode()} | more


def base(company_id):
    return f"/api/v1/companies/{company_id}/analysis/sheets"


def test_the_owner_looks_saves_lists_and_puts_away(owner_client, company_id):
    head = csrf_headers(owner_client)
    seen = owner_client.post(f"{base(company_id)}/look", json=body(csv_file()), headers=head)
    assert seen.status_code == 200 and seen.get_json()["row_count"] == 3
    assert owner_client.get(base(company_id)).get_json()["sheets"] == []
    saved = owner_client.post(base(company_id), json=body(csv_file(), name="Days"), headers=head)
    assert saved.status_code == 201
    listed = owner_client.get(base(company_id)).get_json()["sheets"]
    assert [each["name"] for each in listed] == ["Days"]
    away = owner_client.post(f"{base(company_id)}/{listed[0]['id']}/archive", headers=head)
    assert away.get_json()["state"] == "archived"
    assert owner_client.post(base(company_id), json=body(b"x"), headers=head).status_code == 422


def test_staff_cannot_look_or_save_and_a_stranger_sees_nothing(app, owner_client, company_id):
    head = csrf_headers(owner_client)
    owner_client.post(base(company_id), json=body(csv_file(), name="Days"), headers=head)
    owner_client.post("/api/v1/auth/logout", headers=head)
    make_staff(app, company_id)
    login(owner_client, "staff@example.com")
    head = csrf_headers(owner_client)
    for answer in (
        owner_client.post(f"{base(company_id)}/look", json=body(csv_file()), headers=head),
        owner_client.post(base(company_id), json=body(csv_file(), name="X"), headers=head),
        owner_client.get(base(company_id)),
    ):
        assert answer.status_code in (403, 404)
    owner_client.post("/api/v1/auth/logout", headers=head)
    make_user(app, "stranger@example.com")
    login(owner_client, "stranger@example.com")
    assert owner_client.get(base(company_id)).status_code == 404
    assert (
        owner_client.post(
            f"{base(company_id)}/{uuid.uuid4()}/archive", headers=csrf_headers(owner_client)
        ).status_code
        == 404
    )
