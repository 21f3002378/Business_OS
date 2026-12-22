"""Rohan looks at the client before a quote goes out: what is open, and what is late.
Only the ledger and dates; no model is asked."""

from __future__ import annotations

import uuid
from datetime import timedelta
from typing import Any

from app.core.money import format_money
from app.core.task_kinds import TaskContext, TaskKind
from app.engine.steps import record
from app.extensions import db
from app.models.contact import Contact
from app.packs.client_work.enquiries import get_enquiry
from app.services.company.companies import get_company, today_in
from app.services.records import ledger
from app.services.records.receivables import agreed_days

CLIENT_CHECK = "cw.client_check"


def run_client_check(context: TaskContext) -> dict[str, Any]:
    company = get_company(context.company_id)
    enquiry = get_enquiry(context.company_id, uuid.UUID(context.input["enquiry_id"]))
    client = db.session.get_one(Contact, enquiry.contact_id)
    with record(context, "code", "look_at_client") as step:
        today = today_in(company)
        bills = [
            entry
            for entry in ledger.open_entries(company.id, "receivable")
            if entry.contact_id == client.id
        ]
        late = [b for b in bills if b.entry_date + timedelta(days=agreed_days(client)) < today]
        found = {
            "open_minor": sum(bill.open_minor for bill in bills),
            "late_minor": sum(bill.open_minor for bill in late),
            "known": ledger.has_entries_for(company.id, client.id),
        }
        step.output = found
    return found | {"headline": _say(found, company.currency), "currency": company.currency}


def _say(found: dict[str, Any], currency: str) -> str:
    if found["late_minor"]:
        late = format_money(found["late_minor"], currency)
        return f"This client is late with {late}."
    if found["open_minor"]:
        still_open = format_money(found["open_minor"], currency)
        return f"This client still owes {still_open}, and nothing of it is late."
    if found["known"]:
        return "This client has paid everything."
    return "This is a new client. Nothing is open."


CLIENT_CHECK_KIND = TaskKind(
    CLIENT_CHECK,
    run_client_check,
    step_labels={"look_at_client": "Looked up what this client still owes"},
    owner_only=True,
    replaces_older=False,
    asks="Does this client still owe us anything?",
)
