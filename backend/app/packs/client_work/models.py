"""Tables of the client work pack, all prefixed ``cw_`` (decision D74).

What was quoted never changes: a quote keeps the names and prices of its day. Money is not
kept here. An invoice is a receivable in the ledger with the part of the job behind it.
"""

from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    Date,
    ForeignKey,
    Index,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    false,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.extensions import db
from app.models.base import CompanyScoped, check_enum, jsonb_column, sequence_column

PRICE_ITEM_STATUSES = ("active", "archived")
# "replaced": the client never answered, and a newer quote was approved
QUOTE_STATUSES = ("sent", "accepted", "declined", "replaced")
# What has to happen before the money for it is asked
PART_KEYS = ("start", "middle", "end")
# All before the work, in parts (before, middle, end), or all after the work (S20-04)
PAYMENT_WAYS = ("before", "parts", "after")
# A piece of a job: planned (only a plan), given (a person has the work), done
PIECE_STATUSES = ("planned", "given", "done")


class PriceItem(CompanyScoped, db.Model):
    """One kind of work and what one unit of it costs."""

    __tablename__ = "cw_price_items"
    __table_args__ = (
        CheckConstraint("price_minor > 0", name="price_positive"),
        # Kabir chooses by name, so one name means one line
        Index(
            "uq_cw_price_items_company_id_name",
            "company_id",
            text("lower(name)"),
            unique=True,
            postgresql_where=text("status = 'active'"),
        ),
    )

    name: Mapped[str] = mapped_column(String(80), nullable=False)
    # What is counted: "each", "page", "month"
    unit: Mapped[str] = mapped_column(String(20), nullable=False)
    price_minor: Mapped[int] = mapped_column(BigInteger, nullable=False)
    status: Mapped[str] = mapped_column(
        check_enum("cw_price_item_status", *PRICE_ITEM_STATUSES),
        nullable=False,
        default="active",
        server_default="active",
    )


class Enquiry(CompanyScoped, db.Model):
    """What a client wrote. How far it is comes from its task and its quotes."""

    __tablename__ = "cw_enquiries"
    __table_args__ = (UniqueConstraint("company_id", "request_id"),)

    seq: Mapped[int] = sequence_column()
    contact_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("contacts.id"), nullable=False, index=True
    )
    text: Mapped[str] = mapped_column(Text, nullable=False)
    received_on: Mapped[date] = mapped_column(Date, nullable=False)
    # Made by the page, so that a double click gives one enquiry
    request_id: Mapped[uuid.UUID | None] = mapped_column()
    # One team of the company asked another for work: no quote, no invoice, no payment (S36-06)
    internal: Mapped[bool] = mapped_column(nullable=False, default=False, server_default=false())


ORDER_STATES = ("reading", "waiting_for_client", "complete", "needs_owner")
MESSAGE_BY = ("client", "business")


class OrderDetail(CompanyScoped, db.Model):
    """What Meera read from an enquiry and its messages, in the words of the form (S31-02)."""

    __tablename__ = "cw_order_details"

    seq: Mapped[int] = sequence_column()
    enquiry_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("cw_enquiries.id"), nullable=False, unique=True
    )
    form_key: Mapped[str] = mapped_column(String(40), nullable=False)
    form_version: Mapped[int] = mapped_column(nullable=False)
    # {field: {words, value}}; missing: [field]; questions: {field: question}
    details: Mapped[dict[str, Any]] = jsonb_column()
    missing: Mapped[list[str]] = mapped_column(
        JSONB, nullable=False, default=list, server_default=text("'[]'::jsonb")
    )
    questions: Mapped[dict[str, Any]] = jsonb_column()
    # What the client asked that is not for the form, in their words
    for_the_owner: Mapped[str] = mapped_column(Text, nullable=False, default="", server_default="")
    language: Mapped[str] = mapped_column(String(10), nullable=False, default="en")
    state: Mapped[str] = mapped_column(check_enum("cw_order_state", *ORDER_STATES, length=20))
    # Why the owner has to look at it
    reason: Mapped[str | None] = mapped_column(Text)
    # Of the texts that were read: the same texts are never read twice
    texts_hash: Mapped[str] = mapped_column(String(64), nullable=False)


class EnquiryMessage(CompanyScoped, db.Model):
    """A later text of an enquiry: the client's answer, or the questions the owner sent."""

    __tablename__ = "cw_enquiry_messages"

    seq: Mapped[int] = sequence_column()
    enquiry_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("cw_enquiries.id"), nullable=False, index=True
    )
    by: Mapped[str] = mapped_column(check_enum("cw_message_by", *MESSAGE_BY))
    text: Mapped[str] = mapped_column(Text, nullable=False)
    written_on: Mapped[date] = mapped_column(Date, nullable=False)


class Quote(CompanyScoped, db.Model):
    """What the owner approved, word for word."""

    __tablename__ = "cw_quotes"
    __table_args__ = (
        UniqueConstraint("company_id", "number"),
        CheckConstraint("total_minor > 0", name="total_positive"),
        CheckConstraint("discount_percent BETWEEN 0 AND 100", name="discount_is_a_percentage"),
        Index(
            "uq_cw_quotes_one_at_a_time",
            "enquiry_id",
            unique=True,
            postgresql_where=text("status IN ('sent', 'accepted')"),
        ),
    )

    number: Mapped[int] = mapped_column(nullable=False)
    enquiry_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("cw_enquiries.id"), nullable=False)
    contact_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("contacts.id"), nullable=False, index=True
    )
    quoted_on: Mapped[date] = mapped_column(Date, nullable=False)
    valid_until: Mapped[date] = mapped_column(Date, nullable=False)
    discount_percent: Mapped[int] = mapped_column(nullable=False, default=0, server_default="0")
    total_minor: Mapped[int] = mapped_column(BigInteger, nullable=False)
    letter: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(
        check_enum("cw_quote_status", *QUOTE_STATUSES),
        nullable=False,
        default="sent",
        server_default="sent",
    )
    answered_on: Mapped[date | None] = mapped_column(Date)
    payment_way: Mapped[str] = mapped_column(
        check_enum("cw_payment_way", *PAYMENT_WAYS),
        nullable=False,
        default="parts",
        server_default="parts",
    )
    # The day the owner was given a text to ask the client about this quote (S20-07)
    followed_up_on: Mapped[date | None] = mapped_column(Date)
    # How many rounds of work the quote includes: the first cut is round 1 (S33-02)
    rounds_included: Mapped[int] = mapped_column(nullable=False, default=2, server_default="2")


class QuoteLine(CompanyScoped, db.Model):
    """One line of a quote, with the name and price of that day."""

    __tablename__ = "cw_quote_lines"
    __table_args__ = (
        UniqueConstraint("quote_id", "position"),
        CheckConstraint("quantity > 0", name="quantity_positive"),
        CheckConstraint("price_minor > 0", name="price_positive"),
    )

    quote_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("cw_quotes.id"), nullable=False)
    position: Mapped[int] = mapped_column(nullable=False)
    price_item_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("cw_price_items.id"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    unit: Mapped[str] = mapped_column(String(20), nullable=False)
    quantity: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    price_minor: Mapped[int] = mapped_column(BigInteger, nullable=False)


class JobPart(CompanyScoped, db.Model):
    """One part of what the client pays, and when it is due. The job is an accepted quote."""

    __tablename__ = "cw_job_parts"
    __table_args__ = (
        UniqueConstraint("quote_id", "position"),
        # Numbers without gaps, each one once
        UniqueConstraint("company_id", "invoice_number"),
        CheckConstraint("amount_minor > 0", name="amount_positive"),
    )

    quote_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("cw_quotes.id"), nullable=False)
    position: Mapped[int] = mapped_column(nullable=False)
    key: Mapped[str] = mapped_column(check_enum("cw_job_part_key", *PART_KEYS), nullable=False)
    amount_minor: Mapped[int] = mapped_column(BigInteger, nullable=False)
    # The start is "done" when the client says yes
    done_on: Mapped[date | None] = mapped_column(Date)
    invoice_number: Mapped[int | None] = mapped_column()
    invoiced_on: Mapped[date | None] = mapped_column(Date)
    # The client said yes to this part, as the owner recorded it (S20-05): the next one may start
    client_ok_on: Mapped[date | None] = mapped_column(Date)
    client_ok_by: Mapped[int | None] = mapped_column(ForeignKey("user.id"))


class JobPiece(CompanyScoped, db.Model):
    """One piece of the work of a job, who does it and when (S18-05).

    The job is an accepted quote. A piece is only a plan until the owner says "Yes, give the
    work"; then the person gets a task of ``person.work`` and the piece is "given".
    """

    __tablename__ = "cw_job_pieces"
    __table_args__ = (
        UniqueConstraint("quote_id", "position"),
        CheckConstraint("days BETWEEN 1 AND 60", name="days_in_range"),
    )

    quote_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("cw_quotes.id"), nullable=False, index=True
    )
    position: Mapped[int] = mapped_column(nullable=False)
    title: Mapped[str] = mapped_column(String(120), nullable=False)
    # What is needed to do it: "frontend", "testing"; may be empty
    skill: Mapped[str] = mapped_column(String(40), nullable=False, default="", server_default="")
    person_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("members.id"), index=True)
    days: Mapped[int] = mapped_column(nullable=False)
    # Another piece of the same job that has to be done first
    after_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("cw_job_pieces.id"))
    status: Mapped[str] = mapped_column(
        check_enum("cw_job_piece_status", *PIECE_STATUSES),
        nullable=False,
        default="planned",
        server_default="planned",
    )
    task_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("tasks.id"), index=True)
    starts_on: Mapped[date | None] = mapped_column(Date)
    due_on: Mapped[date | None] = mapped_column(Date)
    # "quote_line:2" or "owner_words"
    source: Mapped[str] = mapped_column(String(40), nullable=False)
    created_by: Mapped[str] = mapped_column(String(64), nullable=False)
    # The editor's own ticks: {key: bool} (S32-04); the check of a hand-in (S32-03)
    ticks: Mapped[dict[str, Any]] = jsonb_column()
    check: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)


class JobBrief(CompanyScoped, db.Model):
    """What the person who does the work reads: written by the Studio lead (S32-03)."""

    __tablename__ = "cw_job_briefs"

    seq: Mapped[int] = sequence_column()
    quote_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("cw_quotes.id"), nullable=False, unique=True
    )
    text: Mapped[str] = mapped_column(nullable=False)
    # What the client must have, one line each; each is a point of the hand-in check
    must_haves: Mapped[list[Any]] = mapped_column(JSONB, nullable=False, default=list)
    # True: code made it from the facts, no model wrote it
    plain: Mapped[bool] = mapped_column(nullable=False, default=False, server_default="false")
    version: Mapped[int] = mapped_column(nullable=False, default=1, server_default="1")


class RepeatingBill(CompanyScoped, db.Model):
    """A bill that comes every month: support, classes, rent (S20-06). Each month's bill is
    prepared on its day and waits for the owner's yes."""

    __tablename__ = "cw_repeating_bills"
    __table_args__ = (
        CheckConstraint("amount_minor > 0", name="amount_positive"),
        CheckConstraint("day_of_month BETWEEN 1 AND 28", name="day_in_every_month"),
    )

    contact_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("contacts.id"), nullable=False, index=True
    )
    title: Mapped[str] = mapped_column(String(120), nullable=False)
    amount_minor: Mapped[int] = mapped_column(BigInteger, nullable=False)
    day_of_month: Mapped[int] = mapped_column(nullable=False)
    starts_on: Mapped[date] = mapped_column(Date, nullable=False)
    ends_on: Mapped[date | None] = mapped_column(Date)
    paused: Mapped[bool] = mapped_column(nullable=False, default=False, server_default="false")
    # The last month a bill was made for, "2026-12"
    last_month: Mapped[str | None] = mapped_column(String(7))


DELIVERY_STATES = ("drafted", "sent", "ok", "changes", "no_answer")
SUPPORT_STATES = ("open", "answered", "sent", "done")


class Delivery(CompanyScoped, db.Model):
    """The finished work of one round, on its way to the client (S33-02). The app sends nothing:
    the owner copies the text and says that it was sent."""

    __tablename__ = "cw_deliveries"
    __table_args__ = (UniqueConstraint("quote_id", "round"),)

    seq: Mapped[int] = sequence_column()
    quote_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("cw_quotes.id"), nullable=False, index=True
    )
    round: Mapped[int] = mapped_column(nullable=False)
    link: Mapped[str] = mapped_column(String(500), nullable=False, default="", server_default="")
    text: Mapped[str] = mapped_column(Text, nullable=False)
    plain: Mapped[bool] = mapped_column(nullable=False, default=False, server_default="false")
    state: Mapped[str] = mapped_column(
        check_enum("cw_delivery_state", *DELIVERY_STATES),
        nullable=False,
        default="drafted",
        server_default="drafted",
    )
    sent_on: Mapped[date | None] = mapped_column(Date)
    answered_on: Mapped[date | None] = mapped_column(Date)
    reminded_on: Mapped[date | None] = mapped_column(Date)
    client_words: Mapped[str] = mapped_column(Text, nullable=False, default="", server_default="")
    # What Sana made of the client's words: ok, changes, question, complaint, not_sure
    sorted_as: Mapped[str | None] = mapped_column(String(20))


class SupportItem(CompanyScoped, db.Model):
    """A message from a client that nobody was waiting for: sorted, and answered for the owner
    to send, or put before the owner at once (S33-04)."""

    __tablename__ = "cw_support_items"

    seq: Mapped[int] = sequence_column()
    contact_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("contacts.id"), nullable=False, index=True
    )
    text: Mapped[str] = mapped_column(Text, nullable=False)
    written_on: Mapped[date] = mapped_column(Date, nullable=False)
    sorted_as: Mapped[str | None] = mapped_column(String(20))
    # A complaint, a refund wish, or something nobody could sort: the owner reads it, the AI
    # writes no answer
    for_the_owner: Mapped[bool] = mapped_column(
        nullable=False, default=False, server_default="false"
    )
    answer: Mapped[str | None] = mapped_column(Text)
    not_known: Mapped[bool] = mapped_column(nullable=False, default=False, server_default="false")
    state: Mapped[str] = mapped_column(
        check_enum("cw_support_state", *SUPPORT_STATES),
        nullable=False,
        default="open",
        server_default="open",
    )
