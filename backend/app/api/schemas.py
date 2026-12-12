"""Pydantic models for API requests and responses (validated by SpecTree)."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.models.contact import CONTACT_KINDS, CONTACT_STATUSES
from app.models.ledger import LEDGER_KINDS, LEDGER_STATUSES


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


class UserOut(BaseModel):
    id: int
    email: str


class MembershipOut(BaseModel):
    company_id: uuid.UUID
    company_name: str
    role: Literal["owner", "staff"]
    is_sample: bool
    packs: list[str] = Field(description="Packs this company uses, for example inventory")


class MeOut(BaseModel):
    user: UserOut
    memberships: list[MembershipOut]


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


class OrgEdgeOut(BaseModel):
    source: uuid.UUID = Field(description="The manager")
    target: uuid.UUID = Field(description="The member who reports to them")
    kind: Literal["reports_to"]


class OrgGraphOut(BaseModel):
    company_id: uuid.UUID
    departments: list[OrgDepartmentOut]
    members: list[OrgMemberOut]
    edges: list[OrgEdgeOut]


class KeyNumberOut(BaseModel):
    key: str
    label: str
    unit: Literal["money", "count", "days"] = Field(description="money is in paise")
    value: int | None = Field(description="Null when there is no data yet")
    note: str | None


class OverviewOut(BaseModel):
    currency: str
    key_numbers: list[KeyNumberOut]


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
    status: Literal[LEDGER_STATUSES]


class LedgerListOut(BaseModel):
    entries: list[LedgerEntryOut]
    next_cursor: str | None


class ContactBalanceOut(BaseModel):
    contact_id: uuid.UUID
    name: str
    owed_to_you_minor: int


class LedgerSummaryOut(BaseModel):
    currency: str
    cash_minor: int
    held_minor: int = Field(description="Part of the cash that belongs to customers until delivery")
    yours_minor: int = Field(description="Cash minus what is held for customers")
    owed_to_you_minor: int
    promised_minor: int = Field(description="Ordered from suppliers and not paid yet")
    customers: list[ContactBalanceOut] = Field(description="Who owes money, the largest first")
