"""Pydantic models for API requests and responses (validated by SpecTree)."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.models.contact import CONTACT_KINDS, CONTACT_STATUSES
from app.models.control import APPLIES_TO, APPROVAL_STATUSES, RULES
from app.models.ledger import LEDGER_KINDS, LEDGER_STATUSES, PAID_BY
from app.models.org import MEMBER_STATUSES
from app.models.work import RUN_STATUSES, STEP_KINDS, TASK_STATUSES
from app.services.company.builder import Chosen


class FieldErrorOut(BaseModel):
    field: str
    message: str


class ErrorDetailOut(BaseModel):
    code: str = Field(description="Machine-readable error code, for example company_not_found")
    message: str = Field(description="Plain-language message the app can show as is")
    fields: list[FieldErrorOut] | None = None


class ErrorOut(BaseModel):
    error: ErrorDetailOut


class PageIn(BaseModel):
    """Query of every list: pass ``next_cursor`` back as ``cursor`` for the next page."""

    model_config = ConfigDict(extra="forbid")

    cursor: str | None = Field(default=None, max_length=500)
    limit: int = Field(default=50, ge=1, le=200)


class HealthOut(BaseModel):
    status: Literal["ok", "degraded"]
    database: Literal["ok", "down"]
    redis: Literal["ok", "down"]
    worker: Literal["ok", "late"] = Field(
        description="The tick of the worker, at most 3 minutes old"
    )


class UserOut(BaseModel):
    id: int
    email: str
    language: Literal["en", "hi"] = Field(default="en", description="The language of the pages")


class LanguageIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    language: Literal["en", "hi"]


class MembershipOut(BaseModel):
    company_id: uuid.UUID
    company_name: str
    role: Literal["owner", "staff"]
    is_sample: bool
    packs: list[str] = Field(description="Packs this company uses, for example inventory")
    archived: bool = Field(description="Put away: hidden, and its employees do nothing")
    speech_agreed: bool = Field(
        default=False, description="The owner agreed that sound may go to the browser's maker"
    )


class DraftOut(BaseModel):
    """A company that the user described and did not create yet."""

    model_config = ConfigDict(from_attributes=True)

    company_id: uuid.UUID
    description: str
    is_sample: bool
    started_at: datetime


class MeOut(BaseModel):
    user: UserOut
    is_admin: bool = Field(default=False, description="Has the role of the control room")
    notice: str = Field(default="", description="A notice from the admin for everybody")
    memberships: list[MembershipOut]
    drafts: list[DraftOut]


class TemplateOut(BaseModel):
    key: str
    version: int
    name: str
    description: str


class TemplateListOut(BaseModel):
    templates: list[TemplateOut]


class CreateCompanyIn(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    name: str = Field(min_length=1, max_length=120)
    template_key: str = Field(min_length=1, max_length=64)
    is_sample: bool = False


class CompanyOut(BaseModel):
    id: uuid.UUID
    name: str
    template_key: str
    template_version: int
    is_sample: bool
    packs: list[str]
    timezone: str
    currency: str
    role: Literal["owner", "staff"] = Field(description="The current user's role here")
    created_at: datetime
    archived_at: datetime | None


class DescribeIn(BaseModel):
    """The owner's own words. Phone numbers and email addresses never reach a model."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    text: str = Field(min_length=1, max_length=3000)


class StartDraftIn(DescribeIn):
    # Empty when the owner ticks boxes; the service asks for two sentences otherwise
    text: str = Field(default="", max_length=3000)
    is_sample: bool = True
    by_hand: bool = Field(default=False, description="Tick everything; no AI reads the text")
    ai_reads: bool | None = Field(
        default=None, description="A real company: may the AI read it? Asked first (D68)"
    )
    terms_version: int | None = Field(default=None, description="The version of the text read")


class AnswersIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    answers: dict[str, bool] = Field(description="By question key. Not mentioned means no")


class QuestionOut(BaseModel):
    key: str
    group: Literal["line", "department", "limit"]
    text: str
    answer: bool | None = Field(description="What the owner said before, if anything")
    lines: list[str] = Field(
        default_factory=list,
        description="Shown only when one of these kinds is ticked; none: always",
    )


class ProposedLineOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    key: str
    label: str


class ProposedLimitOut(BaseModel):
    """A hard limit. It cannot be removed."""

    model_config = ConfigDict(from_attributes=True)

    key: str
    title: str
    text: str


class ProposedDepartmentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    key: str
    name: str
    reason: str
    quoted: bool = Field(description="The reason is in the owner's own words")
    included: bool
    always: bool = Field(description="It cannot be left out")
    without: str | None = Field(description="What is missing when it is left out")
    limits: list[ProposedLimitOut] = Field(description="Limits that come with it")


class ProposedJobOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    needs: list[str] = Field(description="Departments that must be there for this job")
    work: list[str]


class ProposedMemberOut(BaseModel):
    """An AI employee. The first job that fits the departments counts; without one, nobody."""

    model_config = ConfigDict(from_attributes=True)

    key: str
    name: str
    title: str
    department: str
    jobs: list[ProposedJobOut]
    # The processes that wait while nobody holds this post
    stops_without: list[str] = []
    # The CEO: always there, cannot be left out
    must: bool = False
    # Only a person can hold it
    person_only: bool = False


class ProposedPersonOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    name: str | None
    job: str
    department: str | None


class ProposalOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    company_name: str | None
    lines: list[ProposedLineOut]
    departments: list[ProposedDepartmentOut] = Field(description="All we have; see included")
    members: list[ProposedMemberOut]
    people: list[ProposedPersonOut]
    limits: list[ProposedLimitOut]
    outside: list[str] = Field(description="Services the owner uses that we cannot reach")
    planned: bool = Field(description="The owner has not started yet")


class PlanOut(BaseModel):
    company_id: uuid.UUID
    head_name: str = Field(description="Who reads the text: the future head of the company")
    state: Literal["reading", "waiting", "unclear", "questions", "proposal", "created"]
    description: str
    is_sample: bool
    by_hand: bool
    ai_may_read: bool = Field(description="False for a real company, while that is our rule")
    problem: str | None = Field(description="Why the AI cannot read the text now")
    ai_question: bool = Field(
        description="True: a real company, and a service asks for the owner's yes first"
    )
    ai_terms: TermsOut | None = Field(description="The text behind that question")
    questions: list[QuestionOut]
    proposal: ProposalOut | None


class CreateFromPlanIn(Chosen):
    """Exactly what is on the owner's screen. Names of departments cannot be changed."""


class MadeUpOut(BaseModel):
    possible: bool = Field(description="Only for an empty sample company that was described")


class OrgDepartmentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    key: str | None
    name: str
    parent_id: uuid.UUID | None
    sort_order: int


class OrgMemberOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    kind: Literal["ai", "human"]
    role_key: str | None
    display_name: str
    title: str
    department_id: uuid.UUID | None
    reports_to_id: uuid.UUID | None
    status: str
    owner_contact: bool = Field(description="Somebody the owner asks (decision D43)")
    may_open_desk: bool = Field(
        default=True, description="Whether this login may open the desk (S29-07)"
    )


class OrgEdgeOut(BaseModel):
    source: uuid.UUID = Field(description="The manager")
    target: uuid.UUID = Field(description="The member who reports to them")
    kind: Literal["reports_to"]


class FormerMemberOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    display_name: str
    title: str


class OrgLimitOut(BaseModel):
    title: str
    text: str


class ProcessPlanStepOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    number: int = Field(description="Steps with the same number happen at the same time")
    member_id: uuid.UUID
    title: str


class ProcessPlanOut(BaseModel):
    """How a process of the company goes, also when it is not running now."""

    model_config = ConfigDict(from_attributes=True)

    key: str
    name: str
    starts_when: list[str] = Field(description="Empty if somebody has to start it")
    steps: list[ProcessPlanStepOut] = Field(description="In order; who leads it comes last")


class OrgGraphOut(BaseModel):
    company_id: uuid.UUID
    departments: list[OrgDepartmentOut]
    members: list[OrgMemberOut]
    former: list[FormerMemberOut] = Field(description="Who was let go; their work stays")
    edges: list[OrgEdgeOut]
    lines: list[str] = Field(description="What the business does, if it was described")
    office_goods: str = Field(description="What is drawn on the counters of the office")
    limits: list[OrgLimitOut] = Field(description="What no AI employee may ever do here")
    processes: list[ProcessPlanOut]


class LastWorkOut(BaseModel):
    task_id: uuid.UUID
    title: str
    headline: str | None = Field(description="Null for staff when it could name an amount")
    finished_at: datetime


class NextWorkOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    label: str
    starts_at: datetime | None = Field(description="Null for work that waits for something")


class MemberNowOut(BaseModel):
    """What an AI employee does now: the first of their open tasks that says most."""

    member_id: uuid.UUID
    state: Literal[
        "working",
        "needs_help",
        "waits_for_you",
        "waits_for_owner",
        "with_colleagues",
        "waiting",
        "comes_next",
        "free",
        "paused",
        "no_job",
    ]
    task_id: uuid.UUID | None
    title: str | None
    given_by_id: uuid.UUID | None = Field(description="The colleague who asked for it")
    waits_for_ids: list[uuid.UUID]
    more: int = Field(description="Other open tasks of this employee")
    last: LastWorkOut | None = Field(description="The newest work this employee finished")
    next: NextWorkOut | None


class HandoverOut(BaseModel):
    """Somebody asked a colleague for something and still waits for it."""

    task_id: uuid.UUID
    title: str
    from_id: uuid.UUID
    to_id: uuid.UUID
    status: str


class ProcessStepOut(BaseModel):
    task_id: uuid.UUID
    title: str
    member_id: uuid.UUID | None = Field(description="Null for a machine part or a wait")
    status: str
    kind: str = Field(default="work", description="work, job, wait or workflow")
    wait_event: str | None = Field(default=None, description="What a wait is for, in plain words")
    remind_on: datetime | None = None
    default_on: datetime | None = None


class ProcessOut(BaseModel):
    """Work that several employees do together, with its parts in order."""

    task_id: uuid.UUID
    name: str
    because: str | None = Field(description="What started it; null when the owner asked")
    leader_id: uuid.UUID
    status: str
    started_at: datetime
    steps: list[ProcessStepOut]


class RoomNumberOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    department_id: uuid.UUID
    key: str
    label: str
    unit: Literal["money", "count", "days"] = Field(description="money is in paise")
    value: int
    note: str | None


class WorkedTogetherOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    a_id: uuid.UUID
    b_id: uuid.UUID
    times: int = Field(description="Parts of work in the last 30 days")


class RecentHandoverOut(BaseModel):
    """Something that went from one employee to another in the last two minutes."""

    task_id: uuid.UUID
    title: str
    from_id: uuid.UUID
    to_id: uuid.UUID
    at: datetime
    what: Literal["asked", "answered"]


class PersonNowOut(BaseModel):
    """How much work a person has, in numbers only."""

    member_id: uuid.UUID
    to_do: int = Field(description="Given, started or sent back")
    handed_in: int = Field(description="Waiting to be checked")


class LiveOut(BaseModel):
    members: list[MemberNowOut] = Field(description="AI employees only")
    handovers: list[HandoverOut]
    processes: list[ProcessOut]
    rooms: list[RoomNumberOut] = Field(description="One number for each room that has one")
    worked_together: list[WorkedTogetherOut]
    recent: list[RecentHandoverOut]
    people: list[PersonNowOut] = Field(description="Persons who have work, counts only")


class KeyNumberOut(BaseModel):
    key: str
    label: str
    unit: Literal["money", "count", "days"] = Field(description="money is in paise")
    value: int | None = Field(description="Null when there is no data yet")
    note: str | None


class BriefOut(BaseModel):
    task_id: uuid.UUID
    headline: str
    advice: str
    written_at: datetime


class RunsOutOut(BaseModel):
    material: str
    member_id: uuid.UUID = Field(description="The contact to ask for a restock")
    type: str


class BudgetLineOut(BaseModel):
    monthly_credits: int
    spent: int


class OverviewOut(BaseModel):
    budget: BudgetLineOut | None = Field(
        None,
        description="Only when credits are on and most of the month's budget is used. Owner only",
    )
    currency: str
    key_numbers: list[KeyNumberOut]
    runs_out: RunsOutOut | None = Field(
        None, description="A material that is gone today and not being restocked. Owner only"
    )
    brief: BriefOut | None = Field(description="Today's, once it is written. Null for staff")
    next_brief_at: datetime | None = Field(description="Null when nobody writes one here")


class InsightRowOut(BaseModel):
    name: str
    value: int = Field(description="Money in paise, a count or days, as the unit says")
    before: int | None = Field(description="The same in the time before, if there are records")
    note: str | None


class InsightOut(BaseModel):
    key: str
    label: str
    unit: Literal["money", "count", "days"]
    since: date | None
    enough: bool = Field(description="False: too little to say, see why_not")
    why_not: str | None
    rows: list[InsightRowOut]


class InsightsOut(BaseModel):
    currency: str
    insights: list[InsightOut]


class ReportIn(BaseModel):
    kind: Literal["month", "quarter"] = "month"
    back: int = Field(0, ge=0, le=8, description="0 is this one, 1 the one before")


class AmountOut(BaseModel):
    key: str
    label: str
    amount_minor: int


class ReportOut(BaseModel):
    kind: Literal["month", "quarter"]
    back: int
    start: date
    end: date
    currency: str
    earned: list[AmountOut]
    earned_minor: int
    spent: list[AmountOut]
    spent_minor: int
    left_over_minor: int
    from_held_minor: int = Field(description="Of what was earned, paid ahead before")
    paid_ahead_minor: int
    given_back_minor: int
    from_owner_minor: int
    cash_start_minor: int
    cash_end_minor: int
    owed_to_you_minor: int
    you_owe_minor: int
    held_minor: int
    records_since: date | None


class TalkListIn(BaseModel):
    before: int | None = Field(None, ge=0, description="Older than this seq")
    member_id: uuid.UUID | None = Field(None, description="Who to talk to; none: the head")


class TalkIn(BaseModel):
    text: str = Field(min_length=1, max_length=1000)
    request_id: uuid.UUID = Field(description="The same one twice is one message")
    member_id: uuid.UUID | None = Field(None, description="Who to talk to; none: the head")


class ReadyIn(BaseModel):
    key: Literal["what_next", "free_money", "who_owes", "best_sellers"]
    language: Literal["en", "hi"] = "en"
    request_id: uuid.UUID
    member_id: uuid.UUID | None = None


class TalkToldIn(BaseModel):
    message_id: uuid.UUID = Field(description="The line to tell the head, word for word")


class TalkSourceOut(BaseModel):
    label: str
    to: str = Field(description="A page of the app")


class TalkOfferOut(BaseModel):
    key: str
    label: str
    kind: Literal["work", "page", "hire"]
    member_id: uuid.UUID | None
    type: str | None
    to: str | None


class TalkMessageOut(BaseModel):
    id: uuid.UUID
    seq: int
    by: Literal["owner", "head"]
    text: str
    at: datetime
    looked_at: list[str]
    sources: list[TalkSourceOut]
    offers: list[TalkOfferOut]
    unknown: str
    remember: str | None = Field(None, description="Something the owner may keep as a note")
    words_by: Literal["ai", "code"] | None = None
    language: str | None = None
    card: dict | None = Field(
        None, description="What was understood from a sentence to write down; nothing is saved yet"
    )
    people_card: dict | None = Field(
        None, description="People to add that were read from a sentence; nobody is added yet"
    )
    team_card: dict | None = Field(
        None, description="Posts proposed for a goal; nobody is added yet"
    )
    card_dropped: bool = Field(False, description="The owner said the card was not right")


class TalkHeadOut(BaseModel):
    member_id: uuid.UUID
    name: str
    title: str


class TalkAnsweringOut(BaseModel):
    task_id: uuid.UUID
    looked_at: list[str]


class ReadyQuestionOut(BaseModel):
    key: str
    text: str


class TalkOut(BaseModel):
    head: TalkHeadOut | None
    contacts: list[TalkHeadOut] = Field(description="Everybody the owner may talk to")
    messages: list[TalkMessageOut]
    more: bool = Field(description="There are older messages")
    answering: TalkAnsweringOut | None
    can_ask: bool
    why_not: str | None
    ready: list[ReadyQuestionOut]


class TalkForgottenOut(BaseModel):
    deleted: int


class NoteIn(BaseModel):
    text: str = Field(min_length=1, max_length=300)


class NoteOut(BaseModel):
    id: uuid.UUID
    text: str
    at: datetime


class NoteListOut(BaseModel):
    notes: list[NoteOut]


class ContactListIn(PageIn):
    kind: Literal[CONTACT_KINDS] | None = None
    status: Literal[CONTACT_STATUSES] | None = None


class ContactOut(BaseModel):
    id: uuid.UUID
    kind: Literal[CONTACT_KINDS]
    name: str
    email: str | None
    phone: str | None
    status: Literal[CONTACT_STATUSES]
    details: dict[str, Any] = Field(description="Extra fields that the company's template defines")


class ContactListOut(BaseModel):
    contacts: list[ContactOut]
    next_cursor: str | None


class LedgerListIn(PageIn):
    kind: Literal[LEDGER_KINDS] | None = None
    contact_id: uuid.UUID | None = None


class LedgerEntryOut(BaseModel):
    id: uuid.UUID
    entry_date: date
    kind: Literal[LEDGER_KINDS] = Field(description="Only income and expense move cash")
    category: str
    amount_minor: int = Field(description="Always positive, in paise")
    description: str
    contact_name: str | None
    reference: str | None = Field(description="The bank's or marketplace's number, if known")
    paid_by: Literal[PAID_BY] | None = Field(default=None, description="How the money came")
    status: Literal[LEDGER_STATUSES]


class LedgerListOut(BaseModel):
    entries: list[LedgerEntryOut]
    next_cursor: str | None


class ContactBalanceOut(BaseModel):
    contact_id: uuid.UUID
    name: str
    owed_to_you_minor: int


class OpenBillOut(BaseModel):
    id: uuid.UUID
    contact_name: str
    reference: str | None = Field(description="What the bill is called, for example Invoice 3")
    description: str
    entry_date: date
    amount_minor: int
    open_minor: int
    pay_by: date
    is_late: bool


class OpenBillListOut(BaseModel):
    currency: str
    bills: list[OpenBillOut]


class MoneyWayOut(BaseModel):
    paid_by: Literal[PAID_BY] | None = Field(description="None: from before the way was asked")
    amount_minor: int


class MoneyWaysOut(BaseModel):
    currency: str
    month_start: date
    ways: list[MoneyWayOut]
    total_minor: int


class MoneyCameInIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    amount_minor: int = Field(gt=0)
    on: date
    request_id: uuid.UUID = Field(description="Made by the page; a second click sends the same")
    paid_by: Literal[PAID_BY] | None = Field(default=None, description="How the money came")


class ImportIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    text: str = Field(description="A table copied from a spreadsheet, or the text of a CSV file")


class ImportColumnOut(BaseModel):
    written: str
    label: str | None = Field(description="What the app uses it for; null: it is left out")


class ImportLineOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    line: int
    name: str
    phone: str | None
    email: str | None
    amount_minor: int | None
    on: date | None
    reference: str | None
    what: str | None
    customer_is_new: bool
    bill_is_new: bool | None = Field(description="Null: this customer owes nothing")


class ImportProblemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    line: int = Field(description="As in the spreadsheet, with the names of the columns as line 1")
    text: str


class ImportOut(BaseModel):
    currency: str
    columns: list[ImportColumnOut]
    lines: list[ImportLineOut]
    problems: list[ImportProblemOut] = Field(description="With one of these nothing is saved")
    new_customers: int
    new_bills: int
    total_minor: int = Field(description="Of the new bills")


class GoodsLineOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    line: int
    name: str
    unit: str | None
    price_minor: int | None
    old_price_minor: int | None
    kind: str | None
    count: str | None
    on: date | None
    phone: str | None
    what: str | None
    action: str = Field(description="new, same (there already) or changes (a price changes)")


class ImportBatchOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    kind: str
    status: str = Field(description="saved or undone")
    summary: str
    created_at: datetime


class GoodsImportOut(BaseModel):
    kind: str
    currency: str
    columns: list[ImportColumnOut]
    lines: list[GoodsLineOut]
    problems: list[ImportProblemOut] = Field(description="With one of these nothing is saved")
    new: int = Field(description="Lines that are not there already")
    batch: ImportBatchOut | None = Field(description="Set after saving; null: nothing was new")


class ImportBatchListOut(BaseModel):
    batches: list[ImportBatchOut]


class TermsLinkOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    label: str
    url: str


class TermsOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    version: int
    service: str
    company: str
    promises: list[str]
    links: list[TermsLinkOut]
    # What is sent besides text (version 2: single pictures from videos, S41-09)
    also_sends: list[str] = []


class AgreementOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    needed: bool = Field(description="False: no AI service asks for it, or it is a sample company")
    agreed: bool
    agreed_at: datetime | None
    terms: TermsOut | None


class SpeechAgreementOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    needed: bool = Field(description="False in a sample company: speaking is allowed there")
    agreed: bool
    version: int
    text: str = Field(description="Says where the sound goes")


class AgreementIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    agreed: bool
    version: int = Field(description="Of the text that the owner has read")


class LedgerSummaryOut(BaseModel):
    currency: str
    cash_minor: int
    held_minor: int = Field(description="Part of the cash that belongs to customers until delivery")
    yours_minor: int = Field(description="Cash minus what is held for customers")
    owed_to_you_minor: int
    promised_minor: int = Field(description="Ordered from suppliers and not paid yet")
    customers: list[ContactBalanceOut] = Field(description="Who owes money, the largest first")


class WorkOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    key: str
    title: str


class RequestOut(BaseModel):
    """Something the owner can ask this employee for."""

    key: str = Field(description="Pass it as type to ask for this work")
    button: str
    done_by_id: uuid.UUID = Field(description="Who does it; the employee passes it on")


class WorkTimeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    label: str
    next_run_at: datetime | None = Field(description="Null when an event starts it")


class EvidenceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    done: int
    approved: int
    changed: int
    rejected: int
    waiting: int
    corrected: int = Field(description="Tasks where the app corrected the AI's answer")
    marked_right: int
    marked_wrong: int


class TrackRecordOut(BaseModel):
    """What became of the requests for one kind of work."""

    model_config = ConfigDict(from_attributes=True)

    approved: int
    changed: int
    rejected: int
    done_alone: int = Field(description="Done without asking, as a rule of the owner allows")
    marked_wrong: int


class TrustOut(BaseModel):
    """How much one employee may do alone in one kind of work (decision D82)."""

    model_config = ConfigDict(from_attributes=True)

    tool_key: str
    label: str
    costs_money: bool = Field(description="An amount is needed before there is more freedom")
    level: Literal["ask", "report", "allow", "refuse"]
    limit_amount_minor: int | None = Field(description="Above it the employee asks")
    general_limit_minor: int | None = Field(description="Of the rule for everybody, if any")
    next_level: Literal["report", "allow"] | None
    why_not: str | None = Field(description="Why there is no next step now")
    record: TrackRecordOut


class TrustIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    tool_key: str = Field(min_length=1, max_length=64)
    level: Literal["ask", "report", "allow"]
    limit_amount_minor: int | None = Field(default=None, gt=0, le=10**13)


class PerformanceOut(BaseModel):
    """Null where there is too little to say something."""

    model_config = ConfigDict(from_attributes=True)

    done: int
    answered: int | None = Field(description="Pieces of work the owner decided about")
    approved_at_once: int | None = Field(description="Of those: approved without a change")
    marked: int | None
    marked_right: int | None
    cost_micros: int = Field(description="AI cost this month, in millionths of a US dollar")


class SupervisionOut(BaseModel):
    """How the employee is doing, and what the owner can decide. For the owner only."""

    evidence: EvidenceOut
    steps: list[Literal["end_probation", "pause", "go_on", "let_go"]]
    started_on: date | None = Field(description="Null for employees that came with the company")
    ended_on: date | None = Field(description="When the probation ended")
    currency: str
    trust: list[TrustOut] = Field(description="Empty for who changes nothing in the records")
    performance: PerformanceOut


class MemberStepIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    step: Literal["end_probation", "pause", "go_on", "let_go"]


class HireIn(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    wish: str = Field(min_length=3, max_length=500, description="Whom you need, in your words")


class HiringOut(BaseModel):
    can_hire: bool
    member_id: uuid.UUID | None = Field(description="Who hires: the head of the company")
    offers: list[str] = Field(description="The work that somebody can be hired for")


class MarkIn(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    mark: Literal["right", "wrong"]
    note: str | None = Field(default=None, max_length=500, description='Needed for "wrong"')


class ProfileOut(BaseModel):
    member_id: uuid.UUID
    status: Literal[MEMBER_STATUSES]
    can_work: bool = Field(description="False: no job description in the app yet")
    mission: str | None
    responsibilities: list[str]
    out_of_scope: list[str]
    may_use: list[str]
    work: list[WorkOut]
    contact_id: uuid.UUID = Field(description="Whom the owner asks: this employee or one above")
    requests: list[RequestOut] = Field(description="Empty for who is not a contact of the owner")
    works_when: list[WorkTimeOut]
    supervision: SupervisionOut | None = Field(description="Null for staff")


class TaskListIn(PageIn):
    view: Literal["today", "needs_you"] | None = None
    member_id: uuid.UUID | None = None
    q: str | None = Field(None, max_length=100, description="Only work with this in its title")


class ConversationListIn(PageIn):
    member_id: uuid.UUID | None = None
    department_id: uuid.UUID | None = None


class LineOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    key: str
    kind: Literal[
        "started",
        "asked",
        "answered",
        "waits",
        "asked_owner",
        "owner",
        "closed",
        "done",
        "stopped",
    ]
    at: datetime
    from_id: uuid.UUID | None = Field(description="Null for the owner and for the clock")
    to_id: uuid.UUID | None
    text: str | None
    hidden: bool = Field(description="True when only the owner may read it")
    task_id: uuid.UUID


class ConversationHeadOut(BaseModel):
    task_id: uuid.UUID
    title: str
    status: str
    started_at: datetime
    member_ids: list[uuid.UUID]


class ConversationItemOut(ConversationHeadOut):
    last_line: LineOut


class ConversationListOut(BaseModel):
    conversations: list[ConversationItemOut]
    next_cursor: str | None


class ConversationOut(ConversationHeadOut):
    lines: list[LineOut]


class AskForWorkIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    member_id: uuid.UUID
    type: str = Field(min_length=1, max_length=64)
    # A message for the work of the owner's own post (S47-06); other work takes none
    text: str | None = Field(default=None, min_length=1, max_length=4000)


class HeldUpOut(BaseModel):
    member_id: uuid.UUID | None
    status: Literal["retry_scheduled", "needs_help"]
    status_reason: str | None
    next_attempt_at: datetime | None


class TaskOut(BaseModel):
    id: uuid.UUID
    type: str
    title: str
    status: Literal[TASK_STATUSES]
    status_reason: str | None = Field(description="Why it waits or needs help, in plain words")
    headline: str | None = Field(description="The most important sentence of the result")
    because: str | None = Field(description="What started it; null when a person asked")
    member_id: uuid.UUID | None
    contact_id: uuid.UUID | None = Field(description="Who tells the owner about this task")
    created_at: datetime
    updated_at: datetime
    next_attempt_at: datetime | None = Field(description="When a waiting task goes on")
    held_up: HeldUpOut | None = Field(description="The colleague this task waits for, if stuck")
    last_note: dict | None = Field(
        None, description="Work of a person: the newest words about it, for who may read them"
    )
    version_line: str | None = Field(
        None,
        description="Which version did it, in plain words (S47-02); null in lists",
    )


class TaskListOut(BaseModel):
    tasks: list[TaskOut]
    next_cursor: str | None


class StepOut(BaseModel):
    seq: int
    kind: Literal[STEP_KINDS]
    label: str = Field(description="What it did, in plain words")
    error: str | None
    problems: list[str] = Field(description="Mistakes found in the AI's answer")
    model: str | None
    latency_ms: int | None


class RunOut(BaseModel):
    attempt: int
    status: Literal[RUN_STATUSES]
    started_at: datetime
    finished_at: datetime | None
    error: str | None
    tokens_in: int
    tokens_out: int
    cost_micros: int | None = Field(
        description="Millionths of a US dollar at the paid price; null for staff"
    )
    steps: list[StepOut]


class ApprovalOut(BaseModel):
    """Never edited: what is approved is exactly what is shown."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    task_id: uuid.UUID
    requested_by_id: uuid.UUID
    round: int
    status: Literal[APPROVAL_STATUSES]
    summary: str
    amount_minor: int | None
    card: dict[str, Any] = Field(description="Lines, cash left, limits passed, who found what")
    created_at: datetime
    expires_at: datetime
    decided_at: datetime | None
    reason: str | None = Field(description="The owner's words, or why it was closed")
    outcome: dict[str, Any] | None
    rule: Literal["report", "allow"] | None = Field(
        description="Why it was done without asking; null when the owner was asked"
    )


class SeenIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    approval_ids: list[uuid.UUID] = Field(min_length=1, max_length=50)


class TaskDetailOut(TaskOut):
    result: dict[str, Any] | None = Field(description="Its fields depend on the type of task")
    runs: list[RunOut] = Field(description="Every attempt, the newest first")
    approval: ApprovalOut | None = Field(description="The latest request to the owner, if any")
    parts: list[TaskOut] = Field(description="What colleagues do for this task, in order")
    owner_mark: Literal["right", "wrong"] | None
    owner_note: str | None


class ApprovalListIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Literal[APPROVAL_STATUSES] | None = None


class ApprovalListOut(BaseModel):
    approvals: list[ApprovalOut]


class DecisionListOut(BaseModel):
    decisions: list[ApprovalOut]
    next_cursor: str | None


class DecideIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    decision: Literal["approve", "reject", "change"]
    reason: str | None = Field(default=None, max_length=500, description="Needed for a change")


class PolicyIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    tool_key: str = Field(min_length=1, max_length=64)
    rule: Literal[RULES]
    applies_to: Literal[APPLIES_TO] = "all"
    target: str = Field(default="", max_length=64, description="A role key or a member id")
    limit_amount_minor: int | None = Field(default=None, ge=0)
    limit_day_minor: int | None = Field(
        default=None, ge=0, description="The most this employee may do alone in one day"
    )
    limit_quantities: dict[str, str] = Field(default_factory=dict, description="Item id to most")


class PolicyOut(PolicyIn):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID


class ActionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    tool_key: str = Field(validation_alias="name")
    label: str
    costs_money: bool = Field(description="Whether a limit in money makes sense")


class PolicyListOut(BaseModel):
    policies: list[PolicyOut]
    actions: list[ActionOut] = Field(description="What a rule can be made for")
    currency: str


class JobCardOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    mission: str
    duties: list[str]
    locked_limits: list[str] = Field(description="Set by the app: the owner cannot take these away")
    own_limits: list[str]
    may_use: list[str] = Field(description="The kinds of work, to read only")
    changed_by_owner: bool
    can_undo: bool
    warnings: list[str]


class JobCardIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    mission: str = Field(max_length=300)
    duties: list[str] = Field(max_length=30)
    own_limits: list[str] = Field(default_factory=list, max_length=30)


class LevelOptionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    level: Literal["light", "normal", "strong"]
    label: str
    credits: int = Field(description="What the dearest kind of work of this employee costs")


class LevelChoiceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    level: Literal["light", "normal", "strong"] | None
    options: list[LevelOptionOut] = Field(description="Empty: this AI service has no choice")


class LevelIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    level: Literal["light", "normal", "strong"] | None
