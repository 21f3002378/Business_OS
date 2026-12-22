"""The data of a company as a zip of CSV files, for its owner (S15-05).

Every table that holds rows of a company is written. The tables are found through the registry
of SQLAlchemy, so a new table is never forgotten: a test fails when one is neither written nor
in ``SKIP`` with a reason.
"""

from __future__ import annotations

import csv
import io
import json
import uuid
import zipfile
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import Table, select

from app.extensions import db
from app.models.base import CompanyScoped

# Tables that hold a company_id but are not the owner's records, and why
SKIP = {
    "invitations": "links to join: only a scrambled form of each link is kept, and it is of no use",
    "credit_entries": "the book of credits belongs to the owner's wallet, not to one company",
    "company_file_pieces": "text taken out of the files; the files themselves are in the zip",
}
# Private to one login: only the rows of the owner who asks
PRIVATE = {"talk_messages", "talk_notes"}


def company_tables() -> list[Table]:
    """The tables with rows of one company, in the order in which they can be deleted."""
    found: dict[str, Table] = {}
    for mapper in db.Model.registry.mappers:
        table = mapper.local_table
        if issubclass(mapper.class_, CompanyScoped) or (
            "company_id" in table.c and table.name != "companies"
        ):
            found[table.name] = table
    order = {table.name: index for index, table in enumerate(db.metadata.sorted_tables)}
    return sorted(found.values(), key=lambda table: order[table.name])


def exported_tables() -> list[Table]:
    return [table for table in company_tables() if table.name not in SKIP]


def _cell(value: Any) -> str:
    # The bytes of a file are written as the file itself, not into a table
    if value is None or isinstance(value, (bytes, memoryview)):
        return ""
    if isinstance(value, (dict, list)):
        return json.dumps(value, ensure_ascii=False)
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if isinstance(value, (uuid.UUID, Decimal)):
        return str(value)
    return str(value)


def _csv(table: Table, rows: list[Any]) -> bytes:
    out = io.StringIO()
    writer = csv.writer(out)
    names = [column.name for column in table.columns]
    writer.writerow(names)
    for row in rows:
        writer.writerow([_cell(value) for value in row])
    # The BOM lets Excel read the Hindi letters
    return b"\xef\xbb\xbf" + out.getvalue().encode("utf-8")


def build(company_id: uuid.UUID, owner_id: int) -> bytes:
    """The zip. One CSV for each table, and the company itself."""
    from app.models.company import Company

    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        company = Company.__table__
        rows = db.session.execute(select(company).where(company.c.id == company_id)).all()
        archive.writestr("companies.csv", _csv(company, rows))
        for table in exported_tables():
            query = select(table).where(table.c.company_id == company_id)
            if table.name in PRIVATE:
                query = query.where(table.c.user_id == owner_id)
            rows = db.session.execute(query).all()
            archive.writestr(f"{table.name}.csv", _csv(table, rows))
            if table.name == "company_files":
                for row in rows:
                    archive.writestr(f"files/{row.id}/{row.name}", bytes(row.content))
        archive.writestr("README.txt", README)
    return buffer.getvalue()


README = """The data of your company, one file for each kind of record.
The files are CSV: open them with Excel or Google Sheets. Money is in paise (100 paise = 1 rupee).
Your talk with the head of the company is only what you wrote and was answered to you.
"""
