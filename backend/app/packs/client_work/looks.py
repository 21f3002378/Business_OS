"""What the head of a company that works for clients may look at (S10-03)."""

from __future__ import annotations

from typing import Any

from app.core.fact_check import FactBook, spoken_date
from app.core.looks import Look, Nudge, Seen, Source, Urgent
from app.core.money import format_money
from app.core.money_words import TO_BILL
from app.core.names import Names
from app.core.periods import Period
from app.core.scope import scoped
from app.extensions import db
from app.models.company import Company
from app.models.contact import Contact
from app.packs.client_work import compare, enquiries, morning_list
from app.services.company import posts
from app.services.company.companies import today_in
from app.services.records import receivables

CLIENTS = Source("Clients", "/clients")
MONEY = Source("Money", "/money")
MOST_ROWS = 10
_STAGES = {
    "new": "no quote yet",
    "preparing": "a quote is being prepared",
    "to_approve": "a quote waits for your yes",
    "needs_help": "the quote is stuck and needs you",
    "quoted": "quote sent, waiting for the client",
    "declined": "the client said no",
    "withdrawn": "the quote was taken back",
    "expired": "the quote ran out",
    "job": "the client said yes, the job is open",
    "finished": "the job is finished",
}


def clients(company: Company, _: Period | None, names: Names) -> Seen:
    latest = enquiries.list_enquiries(company.id, limit=MOST_ROWS).items
    progress = enquiries.progress_of(company.id, latest)
    who = {
        contact.id: contact.name
        for contact in db.session.scalars(
            scoped(Contact, company.id).where(Contact.id.in_({e.contact_id for e in latest}))
        )
    }
    rows = []
    for enquiry in latest:
        found = progress[enquiry.id]
        row: dict[str, Any] = {
            "client": names.of(who[enquiry.contact_id]),
            "asked_on": spoken_date(enquiry.received_on),
            "now": _STAGES.get(found.stage, found.stage),
        }
        if found.quote:
            row["quote_total"] = format_money(found.quote.total_minor, company.currency)
        rows.append(row)
    today = today_in(company)
    won, jobs = compare.quotes_won(company, today), compare.open_jobs(company, today)
    facts = {
        "latest_enquiries": rows,
        "quotes_won_last_90_days": [{"won": row.value, "note": row.note} for row in won.rows]
        or won.why_not,
        "open_jobs": [
            {
                "job": names.hide(row.name),
                "still_to_bill": format_money(row.value, company.currency),
            }
            for row in jobs.rows
        ]
        or jobs.why_not,
    }

    def teach(book: FactBook) -> None:
        book.general.days.add(compare.WINDOW)
        book.counts |= {len(rows), len(jobs.rows)}
        for enquiry, row in zip(latest, rows, strict=True):
            about = book.about(row["client"])
            about.dates.add(enquiry.received_on)
            quote = progress[enquiry.id].quote
            if quote:
                about.money_minor.add(quote.total_minor)
        for row in won.rows:
            book.counts.add(row.value)
            book.learn(row.note or "", year=today.year, money_next_to=("won", "quote", "जीत"))
        for row in jobs.rows:
            job = names.hide(row.name)
            book.about(job).money_minor.add(row.value)
            book.label(row.value, *TO_BILL)
            book.learn(job, year=today.year, money_next_to=TO_BILL)

    return Seen(facts, teach, (CLIENTS,), enough=bool(rows or jobs.rows))


def unanswered(company: Company) -> Nudge | None:
    latest = enquiries.list_enquiries(company.id, limit=100).items
    progress = enquiries.progress_of(company.id, latest)
    waiting = [enquiry for enquiry in latest if progress[enquiry.id].stage == "new"]
    if not waiting:
        return None
    oldest = db.session.scalars(
        scoped(Contact, company.id).where(Contact.id == waiting[-1].contact_id)
    ).one()
    count = "1 enquiry" if len(waiting) == 1 else f"{len(waiting)} enquiries"
    missing = posts.missing_for(company.id, "quote")
    if missing:
        # Nobody can answer them: the way forward is a post (D124)
        values = {"count": count, "post": posts.title_of(missing[0])}
        return Nudge("enquiries_no_post", values, CLIENTS)
    return Nudge("enquiries", {"count": count, "who": oldest.name}, CLIENTS)


def late_work(company: Company) -> Nudge | None:
    late, _ = morning_list.late_work(company.id, today_in(company))
    if not late:
        return None
    count = "1 piece" if len(late) == 1 else f"{len(late)} pieces"
    oldest = late[0]
    values = {"count": count, "who": oldest.person, "what": oldest.piece.title}
    return Nudge("late_work", values, CLIENTS)


def work(company: Company, _: Period | None, names: Names) -> Seen:
    """The morning list of the scrum master, for a question about the pieces of work."""
    lines = morning_list.lines_of(company.id, today_in(company))
    facts: dict[str, Any] = {"morning_list": [names.hide(line) for line in lines]}
    # The list is about work only: with late bills beside it the answer cannot say "nothing is
    # late" while a client owes money for weeks (review 3)
    late = receivables.late_payments(company)
    customers = (*late.to_remind, *late.reminded)
    shown = sorted(customers, key=lambda each: -each.days_late)[:MOST_ROWS]
    if shown:
        facts["late_payments"] = [
            {"who": names.of(each.name), "days_late": each.days_late} for each in shown
        ]

    def teach(book: FactBook) -> None:
        # "Client C is 14 days late" must pass the check of the numbers
        book.counts.add(len(shown))
        for each in shown:
            book.about(names.of(each.name)).days.add(each.days_late)

    return Seen(facts, teach, (CLIENTS, MONEY) if shown else (CLIENTS,))


URGENT = (
    Urgent("enquiries", 50, unanswered, pack="client_work"),
    Urgent("late_work", 40, late_work, pack="client_work"),
)

LOOKS = (
    Look(
        "clients",
        "Looks at clients and quotes",
        "enquiries, quotes, what clients answered, open jobs",
        clients,
        pack="client_work",
    ),
    Look(
        "job_work",
        "Looks at the work of the jobs",
        "which pieces of the jobs are late, who waits for whom, and who is away today",
        work,
        pack="client_work",
    ),
)
