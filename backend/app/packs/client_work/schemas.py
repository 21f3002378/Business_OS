"""API shapes of the client work pack. Quantities are text, so no precision is lost."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.packs.client_work.models import PART_KEYS, PRICE_ITEM_STATUSES, QUOTE_STATUSES

STAGES = (
    "reading", "waiting_for_client", "needs_owner",
    "new", "preparing", "needs_help", "to_approve", "quoted", "declined", "replaced", "job",
    "finished",
)  # fmt: skip


class _In(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class PriceItemIn(_In):
    name: str = Field(min_length=1, max_length=80)
    unit: str = Field(min_length=1, max_length=20)
    price_minor: int = Field(gt=0)


class PriceItemChangeIn(_In):
    name: str | None = Field(default=None, min_length=1, max_length=80)
    unit: str | None = Field(default=None, min_length=1, max_length=20)
    price_minor: int | None = Field(default=None, gt=0)
    status: Literal[PRICE_ITEM_STATUSES] | None = None


class PriceItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    unit: str
    price_minor: int
    status: Literal[PRICE_ITEM_STATUSES]


class PriceListOut(BaseModel):
    currency: str
    items: list[PriceItemOut]


class NewClientIn(_In):
    name: str = Field(min_length=1, max_length=120)
    email: str | None = Field(default=None, max_length=254)
    phone: str | None = Field(default=None, max_length=32)


class EnquiryIn(_In):
    """Either a known client or a new one."""

    contact_id: uuid.UUID | None = None
    new_client: NewClientIn | None = None
    text: str = Field(description="What the client wrote")
    request_id: uuid.UUID = Field(description="Made by the page; a second click sends the same")


class ChosenLineIn(_In):
    item_id: uuid.UUID
    quantity: Decimal = Field(gt=0)


class PrepareQuoteIn(_In):
    lines: list[ChosenLineIn] | None = Field(
        default=None,
        max_length=50,
        description="What the owner ticked in the price list, so that nobody reads the text",
    )
    payment_way: Literal["before", "parts", "after"] = Field(
        default="parts",
        description="All before the work, in parts (the proposal), or all after the work",
    )


class ClientYesIn(_In):
    on: date | None = Field(default=None, description="The day the client said yes; default today")


class AnswerIn(_In):
    answer: Literal["accepted", "declined"]
    even_if_late: bool = Field(default=False, description="Accept a quote that is too old")


class QuoteLineOut(BaseModel):
    name: str
    unit: str
    quantity: str
    price_minor: int
    total_minor: int


class JobPartOut(BaseModel):
    id: uuid.UUID
    key: Literal[PART_KEYS]
    amount_minor: int
    done_on: date | None = Field(description="For the start: the day the client said yes")
    client_ok_on: date | None = Field(description="The day the client said yes to this part")
    waits_for_client: bool = Field(description="Done, and the next part waits for the client's yes")
    is_next: bool = Field(description="The owner can say now that this is done")
    invoice_number: int | None
    invoiced_on: date | None
    invoice_text: str | None
    invoice_asked: bool = Field(description="The invoice is being prepared or waits for a yes")
    bill_id: uuid.UUID | None = Field(description="The bill in the ledger, for a payment")
    open_minor: int | None = Field(description="What is still to be paid of this invoice")


class QuoteOut(BaseModel):
    id: uuid.UUID
    number: int
    status: Literal[QUOTE_STATUSES]
    quoted_on: date
    valid_until: date
    too_old: bool
    answered_on: date | None
    discount_percent: int
    total_minor: int
    payment_way: Literal["before", "parts", "after"]
    # A text to send when nobody answered for some days (S20-07)
    follow_up: str | None = None
    letter: str
    lines: list[QuoteLineOut]
    parts: list[JobPartOut]


class StuckOut(BaseModel):
    task_id: uuid.UUID
    reason: str | None


class OrderOut(BaseModel):
    """What the Receptionist read from the texts (S31-02)."""

    state: str
    form_key: str
    form_version: int
    details: list[dict[str, Any]] = Field(description="key, label, words, value, by")
    missing: list[dict[str, str]] = Field(description="key, label")
    questions: list[dict[str, str]] = Field(description="key, text")
    questions_text: str = Field(description="One text for the client, to copy")
    questions_sent: bool
    for_the_owner: str
    reason: str | None
    language: str


class MessageOut(BaseModel):
    id: uuid.UUID
    by: str
    text: str
    written_on: date


class WhoOut(BaseModel):
    member_id: uuid.UUID | None
    name: str | None
    title: str | None
    team_id: uuid.UUID | None = Field(description="The department")
    team: str | None


class AskedOut(BaseModel):
    """Who asked for an internal order, and of which team (S45-12, D278). No amount."""

    for_team: WhoOut = Field(description="The leader of the work and their department")
    asked_by: WhoOut = Field(description="The leader who asked; empty when it is not known")
    by_owner: bool = Field(description="The owner's press started the work")
    known: bool = Field(description="False: asked by another team that cannot be read")


class BetweenOut(AskedOut):
    enquiry_id: uuid.UUID
    title: str
    stage: Literal[STAGES]
    asked_on: date


class BetweenIn(_In):
    department_id: uuid.UUID | None = Field(default=None, description="Asked of it or by it")


class BetweenListOut(BaseModel):
    orders: list[BetweenOut]


class EnquiryOut(BaseModel):
    id: uuid.UUID
    contact_id: uuid.UUID
    client: str
    internal: bool = Field(default=False, description="One team asked another for it")
    asked: AskedOut | None = Field(default=None, description="Only for an internal order")
    text: str
    received_on: date
    created_at: datetime
    stage: Literal[STAGES]
    task_id: uuid.UUID | None = Field(description="The open work on a quote")
    stuck: StuckOut | None = Field(description="Why nobody can go on without the owner")
    quote: QuoteOut | None = Field(description="The newest one")
    order: OrderOut | None = Field(default=None, description="What was read from the texts")
    messages: list[MessageOut] = Field(default=[], description="After the first text")


class ClientAnswerIn(_In):
    text: str = Field(min_length=1, max_length=4000)


class OrderChangeIn(_In):
    words: str = Field(max_length=500, description="Empty: take the detail away")
    option: str = Field(default="", max_length=40)


class EnquiryListOut(BaseModel):
    currency: str
    ai_reads: bool = Field(
        description="False: the AI may not read texts here, so the owner chooses the lines"
    )
    enquiries: list[EnquiryOut]
    next_cursor: str | None


# --- The pieces of a job (S18-05) ----------------------------------------------------------


class PieceIn(_In):
    title: str = Field(min_length=1, max_length=120)
    skill: str = Field(default="", max_length=40)
    days: int = Field(ge=1, le=60)
    after: int | None = Field(
        default=None, ge=1, description="The number (from 1) of an earlier piece that comes first"
    )
    person_id: uuid.UUID | None = None


class PlanIn(_In):
    pieces: list[PieceIn] = Field(min_length=1, max_length=15)


class SplitIn(_In):
    words: str = Field(default="", max_length=1000, description="What the owner wants, in words")


class PieceOwnerIn(_In):
    person_id: uuid.UUID | None


class PieceOut(BaseModel):
    id: uuid.UUID
    position: int
    title: str
    skill: str
    days: int
    after_id: uuid.UUID | None
    status: Literal["planned", "given", "done"]
    person_id: uuid.UUID | None
    person_name: str | None
    starts_on: date | None
    due_on: date | None
    source: str
    # Where the work of the person stands: given, started, handed_in, sent_back, done
    work_status: str | None
    task_id: uuid.UUID | None
    late: bool


class PersonOut(BaseModel):
    id: uuid.UUID
    name: str
    title: str


class PiecesOut(BaseModel):
    quote_id: uuid.UUID
    pieces: list[PieceOut]
    people: list[PersonOut]
    can_split: bool = Field(description="An AI product manager holds the post")


class SplitStartedOut(BaseModel):
    task_id: uuid.UUID


class RepeatingBillIn(_In):
    contact_id: uuid.UUID
    title: str = Field(min_length=1, max_length=120)
    amount_minor: int = Field(gt=0)
    day_of_month: int = Field(ge=1, le=28)
    starts_on: date | None = Field(default=None, description="Default: today")


class RepeatingBillOut(BaseModel):
    id: uuid.UUID
    contact_id: uuid.UUID
    client: str
    title: str
    amount_minor: int
    day_of_month: int
    starts_on: date
    ends_on: date | None
    paused: bool
    last_month: str | None


class RepeatingBillsOut(BaseModel):
    bills: list[RepeatingBillOut]


class FollowUpDays(BaseModel):
    days: int = Field(ge=1, le=60)
