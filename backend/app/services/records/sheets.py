"""Sheets in: a CSV or Excel file becomes a dataset the Analyst can be asked about (sprint 44).

Reading is pure code and never runs anything from the file: no formula is calculated (a cell
gives the value Excel saved), no macro is read. A file is first looked at (nothing is saved), then
saved as rows in ``analysis_sheets`` (D67's way). Column names and values are outside text: they
reach a model only as data, never as an order (D261).
"""

from __future__ import annotations

import csv
import io
import json
import re
import uuid
import zipfile
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from functools import cache
from typing import Any

from app.core.errors import AppError, ValidationFailedError
from app.core.history import Actor, audit, emit_event
from app.core.scope import scoped
from app.core.transaction import transaction
from app.engine.catalog.paths import catalog_file
from app.extensions import db
from app.models.analysis import AnalysisSheet
from app.services.company.companies import get_company, origin_for

KINDS = ("date", "list", "number", "money", "hours", "minutes", "percent", "text", "contact")
UPLOAD = "upload:"


@cache
def limits() -> dict[str, Any]:
    path = catalog_file("analysis", "sheets.json")
    return json.loads(path.read_text(encoding="utf-8"))


def _say(key: str, **more: Any) -> str:
    return limits()["words"]["en"][key].format(**more)


@dataclass
class LookColumn:
    key: str
    label: str
    kind: str
    # The kinds the values of this column allow (the owner may change the kind to one of them)
    allowed: list[str]


@dataclass
class Look:
    file_name: str
    sheet: str | None
    sheet_names: list[str]
    columns: list[LookColumn]
    rows: list[list[Any]]
    row_count: int
    problems: list[str] = field(default_factory=list)


@dataclass
class _Table:
    sheet: str | None
    sheet_names: list[str]
    header: list[str]
    body: list[list[Any]]
    problems: list[str]


# --- Reading the file ------------------------------------------------------------------------


def _clean(value: Any, cut: list[bool]) -> Any:
    """One cell: a date stays a date, a number a number, text is trimmed and cut."""
    if value is None:
        return None
    if isinstance(value, bool):
        return str(value)
    if isinstance(value, datetime):
        return value.date() if value.time() == datetime.min.time() else value
    if isinstance(value, int | float | Decimal | date):
        return value
    text = " ".join(str(value).split())
    most = limits()["most_cell_chars"]
    if len(text) > most:
        cut.append(True)
        text = text[:most]
    return text or None


def _refuse(key: str, **more: Any) -> None:
    raise ValidationFailedError(_say(key, **more))


def _csv_table(content: bytes, problems: list[str]) -> _Table:
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = content.decode("cp1252", errors="replace")
        problems.append(_say("cp1252"))
    text = text.lstrip("\ufeff")
    # A tab if the first lines have one, else the sign (comma or semicolon) that is used most
    lines = [line for line in text.splitlines() if line.strip()][:10]
    counts = {sign: sum(line.count(sign) for line in lines) for sign in "\t;,"}
    sign = "\t" if counts["\t"] else max(",;", key=lambda each: counts[each])
    try:
        table = list(csv.reader(io.StringIO(text, newline=""), delimiter=sign))
    except csv.Error:
        _refuse("cannot_read")
    return _Table(None, [], [], [list(row) for row in table], problems)


def _xlsx_table(content: bytes, sheet: str | None, problems: list[str]) -> _Table:
    import openpyxl

    try:
        archive = zipfile.ZipFile(io.BytesIO(content))
    except zipfile.BadZipFile:
        _refuse("not_a_sheet")
    with archive:
        if sum(info.file_size for info in archive.infolist()) > limits()["most_unpacked_bytes"]:
            _refuse("unpacks_too_big")
        names = archive.namelist()
        if any(name.endswith("vbaProject.bin") for name in names):
            _refuse("old_excel")
    try:
        book = openpyxl.load_workbook(io.BytesIO(content), read_only=True, data_only=True)
    except Exception:  # a broken file of any kind: say so in words, never a trace
        _refuse("cannot_read")
    try:
        sheet_names = list(book.sheetnames)
        chosen = sheet if sheet in sheet_names else None
        rows: list[list[Any]] = []
        for name in [chosen] if chosen else sheet_names:
            rows = []
            for row in book[name].iter_rows(values_only=True):
                if len(rows) > limits()["most_rows"] + 50:
                    break
                rows.append(list(row))
            if any(any(cell is not None for cell in row) for row in rows):
                chosen = name
                break
        # A formula that Excel never calculated has no saved value: its cell comes out empty
        if chosen:
            formulas = openpyxl.load_workbook(io.BytesIO(content), read_only=True, data_only=False)
            try:
                shown = book[chosen].iter_rows(values_only=True)
                written = formulas[chosen].iter_rows(values_only=True)
                for values, cells in zip(shown, written, strict=False):
                    if any(
                        isinstance(cell, str) and cell.startswith("=") and value is None
                        for value, cell in zip(values, cells, strict=False)
                    ):
                        problems.append(_say("formulas"))
                        break
            finally:
                formulas.close()
    finally:
        book.close()
    return _Table(chosen, sheet_names, [], rows, problems)


def _read(file_name: str, content: bytes, sheet: str | None) -> _Table:
    if len(content) > limits()["most_bytes"]:
        _refuse("too_big")
    name = file_name.lower().strip()
    problems: list[str] = []
    if name.endswith((".xls", ".xlsm")):
        _refuse("old_excel")
    if name.endswith(".xlsx"):
        table = _xlsx_table(content, sheet, problems)
    elif name.endswith((".csv", ".tsv", ".txt")):
        table = _csv_table(content, problems)
    else:
        _refuse("not_a_sheet")
    cut: list[bool] = []
    rows = [[_clean(cell, cut) for cell in row] for row in table.body]
    rows = [row for row in rows if any(cell is not None for cell in row)]
    if not rows:
        _refuse("empty")
    # The header is the first row with at least two filled cells (or one, in a one-column sheet)
    head_at = next(
        (
            index
            for index, row in enumerate(rows)
            if sum(cell is not None for cell in row) >= min(2, max(len(r) for r in rows))
        ),
        None,
    )
    if head_at is None:
        _refuse("no_header")
    width = max(len(row) for row in rows[head_at:])
    header = [str(cell) if cell is not None else "" for cell in rows[head_at]]
    header += [""] * (width - len(header))
    body = [row + [None] * (width - len(row)) for row in rows[head_at + 1 :]]
    # A column with no name and no values is nothing
    keep = [
        index
        for index in range(width)
        if header[index].strip() or any(row[index] is not None for row in body)
    ]
    header = [header[index] or f"Column {index + 1}" for index in keep]
    body = [[row[index] for index in keep] for row in body]
    if not header:
        _refuse("no_columns")
    if len(header) > limits()["most_columns"]:
        _refuse("too_many_columns", limit=limits()["most_columns"])
    # A total at the end of an export is not a row of the data
    if (
        body
        and isinstance(body[-1][0], str)
        and body[-1][0].strip().lower() in limits()["total_words"]
    ):
        problems.append(_say("total_row", label=body[-1][0]))
        body = body[:-1]
    if len(body) > limits()["most_rows"]:
        _refuse("too_many_rows", limit=limits()["most_rows"])
    if not body:
        _refuse("empty")
    if cut:
        problems.append(_say("cells_cut", limit=limits()["most_cell_chars"]))
    return _Table(table.sheet, table.sheet_names, header, body, [*table.problems, *problems])


# --- The kind of each column -----------------------------------------------------------------

_NUMBER = re.compile(r"^[-+]?\d[\d,]*(\.\d+)?$|^[-+]?\.\d+$")


def _as_date(value: Any) -> date | None:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if not isinstance(value, str):
        return None
    text = value.strip()
    for form in limits()["date_formats"]:
        try:
            return datetime.strptime(text, form).date()
        except ValueError:
            continue
    return None


def _as_number(value: Any) -> float | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, int | float | Decimal):
        return float(value)
    if not isinstance(value, str):
        return None
    text = (
        value.strip().replace("₹", "").replace("Rs.", "").replace("Rs", "").replace("%", "").strip()
    )
    if not _NUMBER.match(text):
        return None
    try:
        return float(Decimal(text.replace(",", "")))
    except InvalidOperation:
        return None


# The same reading of a cell for other readers of a saved sheet (the social exports, S46-10)
as_date = _as_date
as_number = _as_number


def _key_of(label: str, taken: set[str]) -> str:
    key = re.sub(r"[^a-z0-9]+", "_", label.lower()).strip("_")
    key = re.sub(r"^[0-9_]+", "", key)[:30] or "column"
    base, count = key, 2
    while key in taken:
        key = f"{base}_{count}"
        count += 1
    taken.add(key)
    return key


def _kinds_allowed(values: list[Any]) -> list[str]:
    """Every kind the filled values of a column can be read as."""
    filled = [value for value in values if value is not None]
    allowed = ["text"]
    if not filled:
        return allowed
    share = limits()
    if sum(_as_date(value) is not None for value in filled) / len(filled) >= share["date_share"]:
        allowed.append("date")
    if (
        sum(_as_number(value) is not None for value in filled) / len(filled)
        >= share["number_share"]
    ):
        allowed += ["number", "money", "hours", "minutes", "percent"]
    if len({str(value) for value in filled}) <= share["most_list_values"]:
        allowed.append("list")
    allowed.append("contact")
    return allowed


def _kind_found(label: str, values: list[Any], allowed: list[str]) -> str:
    words = set(re.findall(r"[\w₹%]+", label.lower()))
    if "date" in allowed:
        return "date"
    if "number" in allowed:
        has_rupee = any(isinstance(value, str) and "₹" in value for value in values)
        if has_rupee or words & set(limits()["money_words"]):
            return "money"
        if words & set(limits()["hours_words"]):
            return "hours"
        if words & set(limits()["minutes_words"]):
            return "minutes"
        if words & {"%", "percent", "percentage"}:
            return "percent"
        return "number"
    return "list" if "list" in allowed else "text"


def _convert(value: Any, kind: str) -> Any:
    """The value as it is kept: a date as text, a number as a float, money in paise."""
    if value is None:
        return None
    if kind == "date":
        found = _as_date(value)
        return found.isoformat() if found else None
    if kind in ("number", "hours", "minutes", "percent"):
        return _as_number(value)
    if kind == "money":
        number = _as_number(value)
        return None if number is None else int(round(number * 100))
    if isinstance(value, date):
        return value.isoformat()
    return str(value)


def _columns_of(table: _Table) -> list[LookColumn]:
    taken: set[str] = set()
    columns = []
    for index, label in enumerate(table.header):
        values = [row[index] for row in table.body]
        allowed = _kinds_allowed(values)
        columns.append(
            LookColumn(
                _key_of(label, taken),
                label.strip()[:60],
                _kind_found(label, values, allowed),
                allowed,
            )
        )
    return columns


def _shown(value: Any) -> Any:
    if isinstance(value, datetime | date):
        return value.isoformat()
    return value


# --- Look, then save -------------------------------------------------------------------------


def look(company_id: uuid.UUID, file_name: str, content: bytes, sheet: str | None = None) -> Look:
    """What would be saved. Nothing is written."""
    get_company(company_id)
    table = _read(file_name, content, sheet)
    columns = _columns_of(table)
    return Look(
        file_name=file_name,
        sheet=table.sheet,
        sheet_names=table.sheet_names,
        columns=columns,
        rows=[[_shown(cell) for cell in row] for row in table.body[: limits()["look_rows"]]],
        row_count=len(table.body),
        problems=table.problems,
    )


def save(
    company_id: uuid.UUID,
    file_name: str,
    content: bytes,
    *,
    sheet: str | None,
    kinds: dict[str, str] | None,
    name: str,
    actor: Actor,
) -> AnalysisSheet:
    """Read the same bytes again, apply the owner's changes of kind, keep one sheet."""
    name = " ".join((name or "").split())[:80]
    if not name:
        _refuse("name_needed")
    company = get_company(company_id)
    table = _read(file_name, content, sheet)
    columns = _columns_of(table)
    for column in columns:
        wanted = (kinds or {}).get(column.key)
        if wanted is None:
            continue
        if wanted not in KINDS or wanted not in column.allowed:
            _refuse("kind_not_allowed", column=column.label, kind=wanted)
        column.kind = wanted
    user_id = int(actor.id) if actor.kind == "user" and actor.id and actor.id.isdigit() else None
    with transaction():
        active = db.session.scalar(
            scoped(AnalysisSheet, company_id)
            .where(AnalysisSheet.state == "active")
            .with_only_columns(db.func.count())
        )
        if active >= limits()["most_sheets"]:
            raise AppError(
                _say("too_many_sheets", limit=limits()["most_sheets"]),
                code="too_many_sheets",
                status=409,
            )
        rows = [
            [_convert(row[index], column.kind) for index, column in enumerate(columns)]
            for row in table.body
        ]
        found = AnalysisSheet(
            company_id=company_id,
            name=name,
            file_name=file_name[:160],
            columns=[{"key": c.key, "label": c.label, "kind": c.kind} for c in columns],
            rows=rows,
            row_count=len(rows),
            state="active",
            user_id=user_id,
            data_origin=origin_for(company, actor),
        )
        db.session.add(found)
        db.session.flush()
        details = {"sheet": name, "rows": len(rows), "columns": len(columns), "seq": found.seq}
        audit(
            company_id,
            "analysis.sheet_saved",
            actor=actor,
            target_type="analysis_sheet",
            target_id=found.id,
            details=details,
        )
        emit_event(company_id, "analysis.sheet_saved", details)
    return found


def get_sheet(company_id: uuid.UUID, sheet_id: uuid.UUID) -> AnalysisSheet:
    found = db.session.scalars(
        scoped(AnalysisSheet, company_id).where(AnalysisSheet.id == sheet_id)
    ).one_or_none()
    if found is None:
        from app.core.errors import NotFoundError

        raise NotFoundError(_say("no_such_sheet"), code="no_such_sheet")
    return found


def archive(company_id: uuid.UUID, sheet_id: uuid.UUID, *, actor: Actor) -> AnalysisSheet:
    """Put a sheet away: it is no dataset any more, and its rows stay."""
    with transaction():
        found = get_sheet(company_id, sheet_id)
        if found.state != "archived":
            found.state = "archived"
            audit(
                company_id,
                "analysis.sheet_archived",
                actor=actor,
                target_type="analysis_sheet",
                target_id=found.id,
                details={"sheet": found.name},
            )
            emit_event(company_id, "analysis.sheet_archived", {"sheet": found.name})
    return found


def list_sheets(company_id: uuid.UUID, *, active_only: bool = False) -> list[AnalysisSheet]:
    query = scoped(AnalysisSheet, company_id).order_by(AnalysisSheet.seq)
    if active_only:
        query = query.where(AnalysisSheet.state == "active")
    return list(db.session.scalars(query))


def sheet_key(seq: int) -> str:
    return f"{UPLOAD}{seq}"


def label_of(found: AnalysisSheet) -> str:
    return _say("dataset_label", name=found.name)


# --- The sheets as datasets ------------------------------------------------------------------


def _doc_of(found: AnalysisSheet):
    from app.engine.tools.analysis.datasets import ColumnDoc, DatasetDoc

    columns = tuple(
        ColumnDoc(key=c["key"], label=c["label"], kind=c["kind"]) for c in found.columns
    )
    day = next((c.key for c in columns if c.kind == "date"), None)
    return DatasetDoc(
        key=sheet_key(found.seq),
        label=label_of(found),
        about=f"{found.row_count} rows from the file {found.file_name}, uploaded by the owner.",
        date=day,
        columns=columns,
    )


def _infos(company_id: uuid.UUID):
    from app.engine.tools.analysis.datasets import DatasetInfo

    return [
        DatasetInfo(_doc_of(each), None, each.seq)
        for each in list_sheets(company_id, active_only=True)
    ]


def _frame(company_id: uuid.UUID, key: str, first: date | None, last: date | None):
    from app.engine.tools.analysis.sheet_frame import frame_of_sheet

    if not key.startswith(UPLOAD) or not key[len(UPLOAD) :].isdigit():
        return None
    found = db.session.scalars(
        scoped(AnalysisSheet, company_id).where(
            AnalysisSheet.seq == int(key[len(UPLOAD) :]), AnalysisSheet.state == "active"
        )
    ).one_or_none()
    if found is None:
        return None
    return frame_of_sheet(found.rows, found.columns, first, last)


def register() -> None:
    from app.engine.tools.analysis.datasets import register_provider

    register_provider(_infos, _frame)
