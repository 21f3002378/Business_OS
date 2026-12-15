"""The wallet of an owner: credits left, what each piece of work cost, asking for more."""

import uuid
from datetime import datetime

from flask import Blueprint, g, request
from flask_security import auth_required, current_user
from pydantic import BaseModel, ConfigDict, Field
from spectree import Response

from app.api.schemas import ErrorOut
from app.api.spec import spec
from app.core.scope import company_access
from app.services import credits

bp = Blueprint("wallet", __name__)
TAGS = ["Wallet"]


class CreditsOut(BaseModel):
    on: bool = Field(description="False until the admin switches credits on")
    credits_left: int
    low: bool
    asked: bool = Field(description="An open request for more credits")
    prices: dict[str, int] = Field(description="Credits for each kind of work")


class EntryOut(BaseModel):
    kind: str
    credits: int
    note: str | None
    company_id: uuid.UUID | None
    at: datetime


class EntriesOut(BaseModel):
    credits_left: int
    entries: list[EntryOut]


class AskIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    note: str | None = Field(default=None, max_length=300)


def _state() -> CreditsOut:
    wallet = credits.wallet_of(current_user.id)
    return CreditsOut(
        on=credits.is_on(),
        credits_left=credits.balance(wallet.id),
        low=credits.is_low(wallet.id),
        asked=credits.has_open_request(wallet.id),
        prices=credits.prices(),
    )


@bp.get("/companies/<uuid:company_id>/credits")
@auth_required()
@company_access(role="owner")
@spec.validate(resp=Response(HTTP_200=CreditsOut, HTTP_404=ErrorOut), tags=TAGS)
def company_credits(company_id):
    """What the owner needs to see on a button before work starts. The wallet is the owner's."""
    _ = g.company_id
    return _state()


@bp.get("/wallet/entries")
@auth_required()
@spec.validate(resp=Response(HTTP_200=EntriesOut), tags=TAGS)
def entries():
    wallet = credits.wallet_of(current_user.id)
    return EntriesOut(
        credits_left=credits.balance(wallet.id),
        entries=[
            EntryOut(
                kind=e.kind,
                credits=e.credits,
                note=e.note,
                company_id=e.company_id,
                at=e.created_at,
            )
            for e in credits.entries(current_user.id)
        ],
    )


@bp.post("/wallet/requests")
@auth_required()
@spec.validate(json=AskIn, resp=Response(HTTP_200=CreditsOut), tags=TAGS)
def ask():
    """ "Please add credits": one open request at a time."""
    credits.request_more(current_user.id, request.context.json.note)
    return _state()
