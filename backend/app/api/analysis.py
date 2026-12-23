"""The analysis: sheets the owner uploads, what Tara answered, Excel out (sprint 44).

Everything here is for the owner only (D262): a staff login gets the same answer as for a
company it does not belong to.
"""

from __future__ import annotations

import base64
import binascii
import uuid
from datetime import datetime
from typing import Any

from flask import Blueprint, g, request
from flask import Response as HttpResponse
from flask_security import auth_required, current_user
from pydantic import BaseModel, ConfigDict, Field
from spectree import Response

from app.api.schemas import ErrorOut
from app.api.spec import spec
from app.core.errors import ValidationFailedError
from app.core.history import Actor
from app.core.scope import company_access
from app.engine.packs import enabled_packs
from app.services.company.companies import get_company
from app.services.records import analysis, sheets, sheets_out

bp = Blueprint("analysis", __name__)
TAGS = ["Analysis"]
BASE = "/companies/<uuid:company_id>/analysis"
_ERRORS = {"HTTP_403": ErrorOut, "HTTP_404": ErrorOut, "HTTP_409": ErrorOut, "HTTP_422": ErrorOut}
# 2 MB of file is a third more as text
_MOST_TEXT = sheets.limits()["most_bytes"] * 4 // 3 + 16


class SheetIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    file_name: str = Field(min_length=1, max_length=160)
    content_base64: str = Field(max_length=_MOST_TEXT)
    sheet: str | None = Field(default=None, max_length=120, description="The sheet of a workbook")


class SaveIn(SheetIn):
    name: str = Field(min_length=1, max_length=80)
    kinds: dict[str, str] | None = Field(default=None, description="Column key to chosen kind")


class ColumnOut(BaseModel):
    key: str
    label: str
    kind: str
    allowed: list[str]


class LookOut(BaseModel):
    file_name: str
    sheet: str | None
    sheet_names: list[str]
    columns: list[ColumnOut]
    rows: list[list[Any]]
    row_count: int
    problems: list[str]


class SheetOut(BaseModel):
    id: uuid.UUID
    seq: int
    name: str
    file_name: str
    row_count: int
    state: str
    columns: list[dict[str, Any]]
    created_at: datetime


class SheetsOut(BaseModel):
    sheets: list[SheetOut]


def _content(body: SheetIn) -> bytes:
    try:
        return base64.b64decode(body.content_base64, validate=True)
    except binascii.Error:
        raise ValidationFailedError("The file did not arrive whole. Try again.") from None


def _sheet_out(found) -> SheetOut:
    return SheetOut(
        id=found.id,
        seq=found.seq,
        name=found.name,
        file_name=found.file_name,
        row_count=found.row_count,
        state=found.state,
        columns=found.columns,
        created_at=found.created_at,
    )


@bp.post(f"{BASE}/sheets/look")
@auth_required()
@company_access(role="owner")
@spec.validate(json=SheetIn, resp=Response(HTTP_200=LookOut, **_ERRORS), tags=TAGS)
def look_at_sheet(company_id):
    """Read a CSV or Excel file and say what would be saved. Nothing is saved."""
    body: SheetIn = request.context.json
    found = sheets.look(g.company_id, body.file_name, _content(body), body.sheet)
    return LookOut(
        file_name=found.file_name,
        sheet=found.sheet,
        sheet_names=found.sheet_names,
        columns=[
            ColumnOut(key=c.key, label=c.label, kind=c.kind, allowed=c.allowed)
            for c in found.columns
        ],
        rows=found.rows,
        row_count=found.row_count,
        problems=found.problems,
    )


@bp.post(f"{BASE}/sheets")
@auth_required()
@company_access(role="owner")
@spec.validate(json=SaveIn, resp=Response(HTTP_201=SheetOut, **_ERRORS), tags=TAGS)
def save_sheet(company_id):
    """Keep the sheet as a table that Tara can be asked about."""
    body: SaveIn = request.context.json
    found = sheets.save(
        g.company_id,
        body.file_name,
        _content(body),
        sheet=body.sheet,
        kinds=body.kinds,
        name=body.name,
        actor=Actor.for_user(current_user),
    )
    return _sheet_out(found), 201


@bp.get(f"{BASE}/sheets")
@auth_required()
@company_access(role="owner")
@spec.validate(resp=Response(HTTP_200=SheetsOut, **_ERRORS), tags=TAGS)
def list_the_sheets(company_id):
    """The sheets of the company, the ones put away too."""
    return SheetsOut(sheets=[_sheet_out(each) for each in sheets.list_sheets(g.company_id)])


@bp.post(f"{BASE}/sheets/<uuid:sheet_id>/archive")
@auth_required()
@company_access(role="owner")
@spec.validate(resp=Response(HTTP_200=SheetOut, **_ERRORS), tags=TAGS)
def put_away(company_id, sheet_id):
    """Put a sheet away. It is no table to ask about any more; its rows stay."""
    found = sheets.archive(g.company_id, sheet_id, actor=Actor.for_user(current_user))
    return _sheet_out(found)


class AskIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    question: str = Field(min_length=1, max_length=2000)


class AskOut(BaseModel):
    task_id: uuid.UUID


class ResultOut(BaseModel):
    id: uuid.UUID
    seq: int
    question: str
    asked_by: str
    dataset: str | None
    function: str | None
    settings: dict[str, Any]
    state: str
    table_columns: list[Any]
    table_rows: list[Any]
    chart: dict[str, Any]
    sentences: list[str]
    plain: bool
    language: str
    created_at: datetime


class ResultsOut(BaseModel):
    results: list[ResultOut]


class MaybeResultOut(BaseModel):
    result: ResultOut | None


class ExamplesOut(BaseModel):
    examples: list[str]


def _result_out(found) -> ResultOut:
    return ResultOut.model_validate(found, from_attributes=True)


@bp.post(f"{BASE}/ask")
@auth_required()
@company_access(role="owner")
@spec.validate(json=AskIn, resp=Response(HTTP_201=AskOut, **_ERRORS), tags=TAGS)
def ask_tara(company_id):
    """Ask Tara a question about the numbers. The answer comes in a minute."""
    body: AskIn = request.context.json
    task_id = analysis.ask(
        g.company_id,
        body.question,
        actor=Actor.for_user(current_user),
        user_id=current_user.id,
    )
    return AskOut(task_id=task_id), 201


@bp.get(f"{BASE}/results")
@auth_required()
@company_access(role="owner")
@spec.validate(resp=Response(HTTP_200=ResultsOut, **_ERRORS), tags=TAGS)
def list_the_results(company_id):
    """Tara's earlier answers, the newest first."""
    limit = min(max(request.args.get("limit", 10, type=int), 1), 50)
    before = request.args.get("before", type=int)
    found = analysis.list_results(g.company_id, limit=limit, before=before)
    return ResultsOut(results=[_result_out(each) for each in found])


@bp.get(f"{BASE}/results/by-task/<uuid:task_id>")
@auth_required()
@company_access(role="owner")
@spec.validate(resp=Response(HTTP_200=MaybeResultOut, **_ERRORS), tags=TAGS)
def result_of_task(company_id, task_id):
    """The answer to one question, or none yet."""
    found = analysis.result_by_task(g.company_id, task_id)
    return MaybeResultOut(result=_result_out(found) if found else None)


@bp.get(f"{BASE}/examples")
@auth_required()
@company_access(role="owner")
@spec.validate(resp=Response(HTTP_200=ExamplesOut, **_ERRORS), tags=TAGS)
def examples(company_id):
    """Questions the owner can press, for this kind of company."""
    company = get_company(g.company_id)
    language = "hi" if getattr(company, "language", "en") == "hi" else "en"
    return ExamplesOut(examples=analysis.examples_for(enabled_packs(g.company_id), language))


XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


@bp.get(f"{BASE}/results/<uuid:result_id>/xlsx")
@auth_required()
@company_access(role="owner")
def download_result(company_id, result_id):
    """The answer as an Excel file: the table, a chart and what was asked."""
    found = analysis.get_result(g.company_id, result_id)
    return HttpResponse(
        sheets_out.make_file(found),
        mimetype=XLSX,
        headers={"Content-Disposition": f'attachment; filename="{sheets_out.file_name(found)}"'},
    )


class PriceCheckOut(BaseModel):
    result: dict[str, Any] | None


@bp.get(f"{BASE}/price-check")
@auth_required()
@company_access(role="owner")
@spec.validate(resp=Response(HTTP_200=PriceCheckOut, **_ERRORS), tags=TAGS)
def price_check(company_id):
    """The cards of the newest price check, or none yet."""
    return PriceCheckOut(result=analysis.latest_price_check(g.company_id))
