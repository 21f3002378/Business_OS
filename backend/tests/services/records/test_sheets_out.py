"""Tara's answer as an Excel file (sprint 44, S44-09)."""

import io
import uuid

import openpyxl

from app.extensions import db
from app.models.analysis import AnalysisResult
from app.services.records import sheets_out
from conftest import csrf_headers, login, make_staff, make_user


def keep(company_id, **more):
    values = {
        "id": uuid.uuid4(),
        "company_id": company_id,
        "question": "Which product sells least?",
        "asked_by": "owner",
        "state": "answered",
        "dataset": "sales",
        "function": "top_n",
        "table_columns": [
            {"key": "name", "label": "Product", "kind": "text"},
            {"key": "value", "label": "Amount", "kind": "money"},
        ],
        "table_rows": [
            {"name": "Jar", "value": 1_250_000},
            {"name": "=HYPERLINK(1)", "value": 90_000},
        ],
        "chart": {
            "type": "bar",
            "title": "Top",
            "labels": ["Jar", "=HYPERLINK(1)"],
            "series": [{"label": "Amount", "values": [1_250_000, 90_000], "kind": "actual"}],
            "unit": "money",
        },
        "sentences": ["Jar sold most."],
        "language": "en",
        "data_origin": "generated",
    }
    found = AnalysisResult(**(values | more))
    db.session.add(found)
    db.session.commit()
    return found


def read(content):
    return openpyxl.load_workbook(io.BytesIO(content))


def test_the_file_opens_with_the_table_and_a_chart(ctx, company_id):
    book = read(sheets_out.make_file(keep(company_id)))
    assert book.sheetnames == ["Table", "About"]
    table = book["Table"]
    assert [c.value for c in table[1]][:2] == ["Product", "Amount"]
    assert len(table._charts) == 1
    chart = table._charts[0]
    assert type(chart).__name__ == "BarChart"
    reference = chart.series[0].val.numRef.f
    assert reference.endswith("$3") and "$2" in reference
    about = book["About"]
    assert about["B1"].value == "Which product sells least?"
    assert any("calculated by code" in str(c.value) for c in about["B"])


def test_a_table_chart_adds_no_chart_and_a_line_guess_is_dashed(ctx, company_id):
    plain = keep(company_id, chart={"type": "table", "title": "", "labels": [], "series": []})
    assert read(sheets_out.make_file(plain))["Table"]._charts == []
    line = keep(
        company_id,
        chart={
            "type": "line",
            "title": "Next",
            "labels": ["a", "b"],
            "series": [
                {"label": "Now", "values": [1, 2], "kind": "actual"},
                {"label": "A rough guess", "values": [2, 3], "kind": "guess"},
            ],
            "unit": "count",
        },
    )
    chart = read(sheets_out.make_file(line))["Table"]._charts[0]
    assert type(chart).__name__ == "LineChart" and len(chart.series) == 2
    assert chart.series[1].graphicalProperties.line.dashStyle == "dash"


def test_a_text_like_a_formula_stays_text(ctx, company_id):
    table = read(sheets_out.make_file(keep(company_id)))["Table"]
    cell = table["A3"]
    assert cell.value == "=HYPERLINK(1)" and cell.data_type == "s"
    # In the chart's own cells too
    assert table["D3"].data_type == "s"
    plain = keep(company_id, question="=1+1")
    about = read(sheets_out.make_file(plain))["About"]
    assert about["B1"].data_type == "s"


def test_money_is_in_rupees_with_the_format(ctx, company_id):
    table = read(sheets_out.make_file(keep(company_id)))["Table"]
    assert table["B2"].value == 12_500 and table["B2"].number_format == sheets_out.RUPEES


def test_the_file_name_has_safe_letters_only(ctx, company_id):
    name = sheets_out.file_name(keep(company_id, question="Who \\ / owes ../me?"))
    assert name.endswith(".xlsx") and not set(name) & set('\\/:*?"<>|')


def test_the_owner_downloads_staff_and_strangers_cannot(app, owner_client, company_id):
    found = keep(company_id)
    url = f"/api/v1/companies/{company_id}/analysis/results/{found.id}/xlsx"
    answer = owner_client.get(url)
    assert answer.status_code == 200
    assert "attachment" in answer.headers["Content-Disposition"]
    assert read(answer.data).sheetnames == ["Table", "About"]
    owner_client.post("/api/v1/auth/logout", headers=csrf_headers(owner_client))
    make_staff(app, company_id)
    login(owner_client, "staff@example.com")
    assert owner_client.get(url).status_code in (403, 404)
    owner_client.post("/api/v1/auth/logout", headers=csrf_headers(owner_client))
    make_user(app, "stranger@example.com")
    login(owner_client, "stranger@example.com")
    assert owner_client.get(url).status_code == 404
