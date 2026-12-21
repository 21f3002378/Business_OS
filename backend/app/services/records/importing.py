"""Bringing customers and their unpaid bills into a real company (decision D67).

The owner pastes a table, or the text of a CSV file. ``look_at`` says line by line what was
understood and saves nothing. ``save`` reads the same text again and saves all of it or nothing.
What is there already is never added a second time.
"""

from __future__ import annotations

import csv
import io
import re
import uuid
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from typing import Any

from sqlalchemy import select

from app.core.errors import AppError, ValidationFailedError
from app.core.fact_check import MONTHS
from app.core.history import Actor, audit, emit_event
from app.core.money import format_money
from app.core.scope import scoped
from app.core.transaction import transaction
from app.extensions import db
from app.models.company import Company
from app.models.contact import Contact
from app.models.ledger import LedgerEntry
from app.services.company.companies import get_company, today_in
from app.services.records import ledger
from app.services.records.contacts import create_contact
from app.services.records.receivables import WHO_PAYS

MOST_LINES = 500
LONGEST_TEXT = 300_000
# A hundred crore rupees in paise. More is a slip of the finger
MOST_MINOR = 100_000_000_000
FIRST_YEAR = 2000
WITHOUT_WORDS = "From before the app"

# What the first line may call a column, the best word first. Compared without signs and case
COLUMNS: dict[str, tuple[str, ...]] = {
    "name": ("customer name", "client name", "party name", "name", "customer", "client", "party")
    + ("particulars", "ledger name", "account name"),
    "phone": ("phone", "phone number", "phone no", "mobile", "mobile number", "mobile no")
    + ("whatsapp", "whatsapp number", "contact number", "contact no", "contact"),
    "email": ("email", "e mail", "email address", "email id", "mail", "mail id"),
    "amount": ("balance", "balance due", "outstanding", "outstanding amount", "owes")
    + ("amount due", "due amount", "pending", "pending amount", "closing balance", "unpaid")
    + ("open amount", "amount", "due", "bill amount", "invoice amount", "total"),
    "date": ("bill date", "invoice date", "date of bill", "date of invoice", "date", "since"),
    "reference": ("bill no", "bill number", "invoice no", "invoice number", "invoice", "bill")
    + ("inv no", "reference", "ref", "ref no", "voucher no"),
    "what": ("what for", "for", "description", "details", "work", "item", "remarks", "note"),
}
LABELS = {
    "name": "Customer",
    "phone": "Phone",
    "email": "Email",
    "amount": "Still to pay",
    "date": "Date of the bill",
    "reference": "Bill number",
    "what": "What for",
}
_SUM = {"total", "grand total", "sum", "totals", "subtotal", "sub total"}

_EMAIL = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+")
_CURRENCY = re.compile(r"^(?:₹|rs\.?|inr)\s*|\s*(?:/-|₹|rs\.?|inr)$", re.IGNORECASE)
# 120000.50, 1,20,000.50 and 120,000.50, but not 1.200,50 and not 5,00
_AMOUNT = re.compile(r"(?:\d+|\d{1,3}(?:,\d{2,3})*,\d{3})(?:\.\d{1,2})?")
_DAY_FIRST = re.compile(r"(\d{1,2})[/.-](\d{1,2})[/.-](\d{4}|\d{2})")
_ISO = re.compile(r"(\d{4})-(\d{1,2})-(\d{1,2})(?:[T ][\d:.]+)?")
_WITH_WORD = re.compile(r"(\d{1,2})(?:st|nd|rd|th)?[\s/-]+([a-z]{3,9})\.?,?[\s/-]+(\d{4}|\d{2})")


class _Unclear(ValueError):
    """Something in a line that the owner has to write in another way."""


@dataclass(frozen=True)
class Problem:
    # The number of the line as the table has it, with the names of the columns as line 1
    line: int
    text: str


@dataclass
class Line:
    line: int
    name: str
    phone: str | None = None
    email: str | None = None
    amount_minor: int | None = None
    on: date | None = None
    reference: str | None = None
    what: str | None = None
    customer_is_new: bool = False
    # None: the customer owes nothing
    bill_is_new: bool | None = None


@dataclass(frozen=True)
class Column:
    written: str
    # None: the column is left out
    meaning: str | None


@dataclass
class Look:
    columns: list[Column]
    lines: list[Line]
    problems: list[Problem]

    @property
    def new_customers(self) -> int:
        return sum(line.customer_is_new for line in self.lines)

    @property
    def new_bills(self) -> list[Line]:
        return [line for line in self.lines if line.bill_is_new]

    @property
    def total_minor(self) -> int:
        return sum(line.amount_minor for line in self.new_bills)


@dataclass
class _Person:
    """A customer who is there already, or who will be."""

    name: str
    phone: str | None
    email: str | None
    id: uuid.UUID | None = None
    lines: list[Line] = field(default_factory=list)

    def can_be(self, line: Line) -> bool:
        return (
            self.name.casefold() == line.name.casefold()
            and (not self.phone or not line.phone or _digits(self.phone) == _digits(line.phone))
            and (not self.email or not line.email or self.email.casefold() == line.email.casefold())
        )


# --- Looking and saving -------------------------------------------------------------------


def look_at(company_id: uuid.UUID, text: str) -> Look:
    """What the table says, and what is wrong with it. Nothing is saved."""
    return _read(_real_company(company_id), text)[0]


def save(company_id: uuid.UUID, text: str, *, actor: Actor) -> Look:
    """All lines or none. The second time there is nothing new to save."""
    with transaction():
        # Two at once: the second one waits here, and finds everything there already
        db.session.execute(select(Company.id).where(Company.id == company_id).with_for_update())
        look, people = _read(_real_company(company_id), text)
        if look.problems:
            first = look.problems[0]
            raise ValidationFailedError(
                f"Nothing is saved yet. Line {first.line}: {first.text}", code="import_has_problems"
            )
        for person in people:
            if not person.lines:
                continue
            contact_id = person.id
            if contact_id is None:
                contact_id = create_contact(
                    company_id,
                    kind="customer",
                    name=person.name,
                    phone=person.phone,
                    email=person.email,
                    actor=actor,
                ).id
            for line in person.lines:
                if line.bill_is_new:
                    ledger.record_receivable(
                        company_id,
                        line.amount_minor,
                        contact_id=contact_id,
                        category="sales",
                        on=line.on,
                        description=_description(line),
                        reference=line.reference,
                        actor=actor,
                    )
        if look.new_customers or look.new_bills:
            details = {
                "customers": look.new_customers,
                "bills": len(look.new_bills),
                "total_minor": look.total_minor,
            }
            audit(
                company_id,
                "records.imported",
                actor=actor,
                target_type="company",
                target_id=company_id,
                details=details,
            )
            emit_event(company_id, "records.imported", details)
    return look


def _real_company(company_id: uuid.UUID) -> Company:
    company = get_company(company_id)
    if company.is_sample:
        raise AppError(
            "Real customers do not belong in a sample company: what is in it may be sent to an "
            "AI service.",
            code="not_in_samples",
            status=409,
        )
    return company


def _read(company: Company, text: str) -> tuple[Look, list[_Person]]:
    columns, rows = _table(text)
    lines, problems = [], []
    for number, row in rows:
        try:
            line = _line(number, row, company)
        except _Unclear as unclear:
            problems += [Problem(number, text) for text in unclear.args]
        else:
            lines.append(line)
    look = Look(columns, lines, problems)
    people = _who_is_who(company, look)
    _which_bills_are_new(company, look, people)
    look.problems.sort(key=lambda problem: problem.line)
    return look, people


# --- The table ----------------------------------------------------------------------------


def _table(
    text: str, words: dict[str, tuple[str, ...]] | None = None, noun: str = "customer"
) -> tuple[list[Column], list[tuple[int, dict[str, str]]]]:
    if len(text) > LONGEST_TEXT:
        raise ValidationFailedError("This table is too long. Please bring it in in parts.")
    text = text.lstrip("\ufeff")
    first = next((line for line in text.splitlines() if line.strip()), "")
    # Excel and Google Sheets paste with tabs. Some programs write CSV with semicolons
    sign = max("\t,;", key=lambda each: (each == "\t" and each in first, first.count(each)))
    try:
        # Only a CSV file puts quotes around a cell
        table = list(csv.reader(io.StringIO(text, newline=""), delimiter=sign))
    except csv.Error as error:
        raise ValidationFailedError("This table cannot be read. Please copy it again.") from error
    rows = [
        (number, [" ".join(cell.split()) for cell in row])
        for number, row in enumerate(table, 1)
        if any(cell.strip() for cell in row)
    ]
    if not rows:
        raise ValidationFailedError(
            "Paste a table first.", fields=[{"field": "text", "message": "It is empty."}]
        )
    head, body = rows[0][1], rows[1:]
    columns = _columns(head, words or COLUMNS, noun)
    if not body:
        raise ValidationFailedError(f"There is no {noun} below the names of the columns.")
    if len(body) > MOST_LINES:
        raise ValidationFailedError(
            f"These are {len(body)} lines. Please bring in at most {MOST_LINES} at once."
        )
    return (
        columns,
        [
            (
                number,
                {
                    column.meaning: cell
                    for column, cell in zip(columns, row, strict=False)
                    if column.meaning
                }
                # More cells than columns: a comma in an amount has cut it in two
                | ({"too_many": "yes"} if any(row[len(columns) :]) else {}),
            )
            for number, row in body
        ],
    )


def _columns(head: list[str], words_of: dict[str, tuple[str, ...]], noun: str) -> list[Column]:
    written = [" ".join(re.sub(r"[^a-z0-9]+", " ", cell.casefold()).split()) for cell in head]
    meanings: dict[int, str] = {}
    for meaning, words in words_of.items():
        found = [written.index(word) for word in words if word in written]
        if found:
            meanings[found[0]] = meaning
    if "name" not in meanings.values():
        raise ValidationFailedError(
            'The first line has to say what each column is, for example "Name", "Phone", '
            '"Amount", "Bill date" and "Bill number". '
            f"We found no column with names of {noun}s.",
            code="no_column_names",
            fields=[{"field": "text", "message": "The names of the columns are missing."}],
        )
    return [Column(cell, meanings.get(number)) for number, cell in enumerate(head)]


# --- One line -----------------------------------------------------------------------------


def _line(number: int, row: dict[str, str], company: Company) -> Line:
    if "too_many" in row:
        raise _Unclear(
            "This line has more columns than the first one. An amount with a comma in it needs "
            "quotes in a CSV file."
        )
    name = row.get("name", "")
    if not name:
        raise _Unclear("The name of the customer is missing.")
    if name.casefold().rstrip(" :") in _SUM:
        raise _Unclear("This looks like the sum of the table, not like a customer. Take it out.")
    if len(name) > 120:
        raise _Unclear("This name is too long.")
    amount, on, phone, email = _read_cells(
        (read_amount, row.get("amount", "")),
        (lambda text: read_date(text) if text else None, row.get("date", "")),
        (_phone, row.get("phone", "")),
        (_email, row.get("email", "")),
    )
    if amount and on is None:
        raise _Unclear("An amount needs the date of the bill, for example 5/3/2026.")
    if amount and on > today_in(company):
        raise _Unclear(f"The date {row['date']} is in the future.")
    reference = row.get("reference") or None
    if reference and not re.search(r"[^\W\d_]", reference):
        # Only a number says little in a letter to the customer
        reference = f"Bill {reference}"
    if reference and len(reference) > 60:
        raise _Unclear("The number of the bill is too long.")
    return Line(
        line=number,
        name=name,
        phone=phone,
        email=email,
        amount_minor=amount or None,
        on=on if amount else None,
        reference=reference if amount else None,
        what=(row.get("what") or None) if amount else None,
    )


def _read_cells(*cells: tuple[Callable[[str], Any], str]) -> list[Any]:
    """Reads them all before it complains, so that the owner corrects a line only once."""
    found, unclear = [], []
    for read, text in cells:
        try:
            found.append(read(text))
        except _Unclear as error:
            unclear += error.args
    if unclear:
        raise _Unclear(*unclear)
    return found


def read_amount(text: str) -> int:
    """Paise. Empty, "-" and 0 mean that the customer owes nothing."""
    cleaned = text.strip()
    if cleaned in ("", "-", "nil", "Nil"):
        return 0
    if re.search(r"\bcr\.?$", cleaned, re.IGNORECASE):
        raise _Unclear(f'"{text}" is money that you owe this customer. Please take the line out.')
    cleaned = re.sub(r"\s*\bdr\.?$", "", cleaned, flags=re.IGNORECASE)
    for _ in range(2):
        # "Rs. 5,000/-" has something on both sides
        cleaned = _CURRENCY.sub("", cleaned).strip()
    if not _AMOUNT.fullmatch(cleaned):
        raise _Unclear(f'The amount "{text}" is not clear. Write it like 120000 or 1,20,000.50.')
    amount = int(Decimal(cleaned.replace(",", "")) * 100)
    if amount > MOST_MINOR:
        raise _Unclear(f'The amount "{text}" is too large. Please check it.')
    return amount


def read_date(text: str) -> date:
    """The day comes first, as in India: 5/3/2026 is the fifth of March."""
    written = text.strip().casefold()
    if found := _ISO.fullmatch(written):
        year, month, day = (int(part) for part in found.groups())
    elif found := _DAY_FIRST.fullmatch(written):
        day, month, year = (int(part) for part in found.groups())
        if month > 12 >= day:
            raise _Unclear(
                f'In "{text}" the month seems to come first. Write the day first, for example '
                "25/3/2026."
            )
    elif (found := _WITH_WORD.fullmatch(written)) and (month := _month(found[2])):
        day, year = int(found[1]), int(found[3])
    else:
        raise _Unclear(f'The date "{text}" is not clear. Write it like 5/3/2026.')
    year += FIRST_YEAR if year < 100 else 0
    try:
        day_found = date(year, month, day)
    except ValueError:
        raise _Unclear(f'There is no such day as "{text}".') from None
    if year < FIRST_YEAR:
        raise _Unclear(f'The date "{text}" is too long ago. Please check it.')
    return day_found


def _month(word: str) -> int | None:
    """ "mar", "march" and "sept"."""
    names = [month.casefold() for month in MONTHS]
    return next((n for n, name in enumerate(names, 1) if name.startswith(word)), None)


def _phone(text: str) -> str | None:
    if not text:
        return None
    if re.fullmatch(r"\d(?:\.\d+)?e\+?\d+", text, re.IGNORECASE):
        raise _Unclear(
            f'Excel has shortened the phone number to "{text}". Make the column wider, or set it '
            "to Text, and copy it again."
        )
    if not len(_digits(text)) >= 6 or len(text) > 32 or re.search(r"[^\W\d_]", text):
        raise _Unclear(f'"{text}" does not look like one phone number.')
    return text


def _email(text: str) -> str | None:
    if text and (not _EMAIL.fullmatch(text) or len(text) > 254):
        raise _Unclear(f'"{text}" does not look like an email address.')
    return text or None


def _digits(phone: str) -> str:
    """The last ten, so that "+91 98..." and "098..." are the same number."""
    return re.sub(r"\D", "", phone)[-10:]


# --- What is there already ----------------------------------------------------------------


def _who_is_who(company: Company, look: Look) -> list[_Person]:
    """The customer of each line. Two people can have the same name, so the phone number or the
    email address decides where it is there."""
    # Nobody who is archived is ever reminded, so a bill must not land there
    query = scoped(Contact, company.id).where(
        Contact.kind.in_(WHO_PAYS), Contact.status != "archived"
    )
    people = [
        _Person(contact.name, contact.phone, contact.email, contact.id)
        for contact in db.session.scalars(query.order_by(Contact.created_at, Contact.id))
    ]
    # A name alone comes last, when everybody is known who could be meant
    for line in sorted(look.lines, key=lambda each: not (each.phone or each.email)):
        fitting = [person for person in people if person.can_be(line)]
        if len(fitting) > 1:
            look.problems.append(
                Problem(
                    line.line,
                    f"There is more than one customer called {line.name}. Write the phone number "
                    "or the email address too.",
                )
            )
            continue
        if fitting:
            person = fitting[0]
            # The next line with the same name and another number is somebody else
            person.phone = person.phone or line.phone
            person.email = person.email or line.email
        else:
            person = _Person(line.name, line.phone, line.email)
            people.append(person)
        person.lines.append(line)
    for person in people:
        person.lines.sort(key=lambda line: line.line)
        if person.id is None and person.lines:
            person.lines[0].customer_is_new = True
    return people


def _which_bills_are_new(company: Company, look: Look, people: list[_Person]) -> None:
    known = [person.id for person in people if person.id and person.lines]
    there: dict[uuid.UUID, dict[tuple, int]] = {each: {} for each in known}
    for entry in db.session.scalars(
        scoped(LedgerEntry, company.id).where(
            LedgerEntry.kind == "receivable",
            LedgerEntry.status == "posted",
            LedgerEntry.contact_id.in_(known),
        )
    ):
        reference = entry.attributes.get("reference")
        key = _bill_key(reference, entry.entry_date, entry.amount_minor, entry.description)
        there[entry.contact_id][key] = entry.amount_minor
    for person in people:
        bills = there.get(person.id, {})
        seen: dict[tuple, int] = {}
        for line in person.lines:
            if line.amount_minor is None:
                continue
            key = _bill_key(line.reference, line.on, line.amount_minor, _description(line))
            if key in seen:
                text = f"This bill stands in line {seen[key]} already."
                if not line.reference:
                    text += " If these are two bills, give each one a number."
                look.problems.append(Problem(line.line, text))
            elif key in bills and bills[key] != line.amount_minor:
                amount = format_money(bills[key], company.currency)
                look.problems.append(
                    Problem(
                        line.line,
                        f"{line.reference} of {line.name} is here already, with {amount}. If money "
                        'came in, use "Money came in" instead.',
                    )
                )
            line.bill_is_new = key not in bills
            seen.setdefault(key, line.line)


def _bill_key(reference: str | None, on: date, amount_minor: int, description: str) -> tuple:
    """A bill is known by its number. Without one, everything about it has to be the same."""
    if reference:
        return (reference.casefold(),)
    return (on, amount_minor, description.casefold())


def _description(line: Line) -> str:
    return (line.what or WITHOUT_WORDS)[:200]
