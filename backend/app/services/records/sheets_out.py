"""An answer of Tara as an Excel file (sprint 44, S44-09).

Made from the kept result, with no model call. Text is always written as text: a client's name
that starts with ``=`` stays a name and never becomes a formula in the owner's Excel."""

from __future__ import annotations

import io
import re
from datetime import date, datetime
from typing import Any

from openpyxl import Workbook
from openpyxl.cell.cell import Cell
from openpyxl.chart import BarChart, DoughnutChart, LineChart, Reference
from openpyxl.styles import Alignment, Font
from openpyxl.utils import get_column_letter

from app.models.analysis import AnalysisResult
from app.services.company.companies import get_company

# Indian grouping: lakhs and crores
RUPEES = '"₹"#,##,##0'
MADE_BY = "Made by BusinessOS from your records. Numbers were calculated by code."
HOW = "Code read your records and worked out the numbers. The sentences only say them in words."
GUESS = Font(italic=True, color="808080")
BOLD = Font(bold=True)
KINDS = {"line": LineChart, "bar": BarChart, "donut": DoughnutChart}


def _text(cell: Cell, value: Any) -> None:
    """Whatever it says, it is text: never a formula."""
    cell.value = "" if value is None else str(value)
    cell.data_type = "s"


def _put(cell: Cell, value: Any, kind: str) -> None:
    if value is None or value == "":
        return
    if kind == "money" and isinstance(value, (int, float)):
        cell.value = value / 100
        cell.number_format = RUPEES
    elif kind in ("number", "hours", "minutes", "percent") and isinstance(value, (int, float)):
        cell.value = value
    elif kind == "date":
        try:
            cell.value = date.fromisoformat(str(value)[:10])
            cell.number_format = "dd-mmm-yyyy"
        except ValueError:
            _text(cell, value)
    else:
        _text(cell, value)


def _table(sheet, found: AnalysisResult) -> int:
    columns = found.table_columns
    for index, column in enumerate(columns, 1):
        cell = sheet.cell(row=1, column=index)
        _text(cell, column["label"])
        cell.font = BOLD
        sheet.column_dimensions[get_column_letter(index)].width = max(14, len(column["label"]) + 4)
    for number, row in enumerate(found.table_rows, 2):
        guessed = str(row.get("guess", "")).lower() in ("yes", "true", "1", "हाँ")
        for index, column in enumerate(columns, 1):
            cell = sheet.cell(row=number, column=index)
            _put(cell, row.get(column["key"]), column["kind"])
            if guessed:
                cell.font = GUESS
    sheet.freeze_panes = "A2"
    return max(len(columns), 1)


def _chart_data(sheet, spec: dict[str, Any], first_column: int) -> tuple[int, int] | None:
    """The numbers of the chart in cells next to the table, which the chart points at."""
    labels, series = spec.get("labels") or [], spec.get("series") or []
    if not labels or not series:
        return None
    money = spec.get("unit") == "money"
    head = sheet.cell(row=1, column=first_column)
    _text(head, "Chart")
    head.font = BOLD
    for number, label in enumerate(labels, 2):
        _text(sheet.cell(row=number, column=first_column), label)
    for offset, each in enumerate(series, 1):
        title = sheet.cell(row=1, column=first_column + offset)
        _text(title, each["label"])
        title.font = BOLD
        for number, value in enumerate(each["values"], 2):
            cell = sheet.cell(row=number, column=first_column + offset)
            cell.value = value / 100 if money else value
            if money:
                cell.number_format = RUPEES
    return len(labels), len(series)


def _chart(sheet, spec: dict[str, Any], first_column: int, size: tuple[int, int]) -> None:
    rows, count = size
    chart = KINDS[spec["type"]]()
    chart.title = spec.get("title") or None
    chart.width, chart.height = 18, 9
    values = Reference(
        sheet, min_col=first_column + 1, max_col=first_column + count, min_row=1, max_row=rows + 1
    )
    names = Reference(sheet, min_col=first_column, min_row=2, max_row=rows + 1)
    chart.add_data(values, titles_from_data=True)
    chart.set_categories(names)
    if spec["type"] != "donut":
        chart.x_axis.title = None
        chart.y_axis.title = "Rupees" if spec.get("unit") == "money" else None
        chart.x_axis.delete = False
        chart.y_axis.delete = False
    for line, each in zip(chart.series, spec["series"], strict=False):
        if each.get("kind") == "guess" and spec["type"] == "line":
            line.graphicalProperties.line.dashStyle = "dash"
    sheet.add_chart(chart, f"{get_column_letter(first_column + count + 2)}2")


def _about(book: Workbook, found: AnalysisResult) -> None:
    sheet = book.create_sheet("About")
    sheet.column_dimensions["A"].width = 28
    sheet.column_dimensions["B"].width = 100
    rows = [
        ("Question", found.question),
        ("Day", found.created_at.date().isoformat() if found.created_at else ""),
        ("How Tara worked it out", HOW),
    ]
    rows += [("Said in words", line) for line in found.sentences]
    rows.append(("", MADE_BY))
    for number, (label, line) in enumerate(rows, 1):
        _text(sheet.cell(row=number, column=1), label)
        sheet.cell(row=number, column=1).font = BOLD
        _text(sheet.cell(row=number, column=2), line)
        sheet.cell(row=number, column=2).alignment = Alignment(wrap_text=True, vertical="top")


def make_file(found: AnalysisResult) -> bytes:
    book = Workbook()
    sheet = book.active
    sheet.title = "Table"
    width = _table(sheet, found)
    spec = found.chart or {}
    if spec.get("type") in KINDS:
        first = width + 2
        size = _chart_data(sheet, spec, first)
        if size:
            _chart(sheet, spec, first, size)
    _about(book, found)
    out = io.BytesIO()
    book.save(out)
    return out.getvalue()


def file_name(found: AnalysisResult) -> str:
    company = get_company(found.company_id)
    words = re.sub(r"[^A-Za-z0-9]+", "-", found.question).strip("-")[:40].strip("-")
    name = re.sub(r"[^A-Za-z0-9]+", "-", company.name).strip("-")[:30].strip("-")
    day = (found.created_at or datetime.now()).date().isoformat()
    return "-".join(part for part in (name, words, day) if part) + ".xlsx"
