"""The owner's control: requests that wait for a decision, and the rules behind them."""

from flask import Blueprint, g, request
from flask_security import auth_required, current_user
from pydantic import BaseModel, ConfigDict, Field
from spectree import Response

from app.api.schemas import (
    ActionOut,
    ApprovalListIn,
    ApprovalListOut,
    ApprovalOut,
    DecideIn,
    DecisionListOut,
    ErrorOut,
    PageIn,
    PolicyIn,
    PolicyListOut,
    PolicyOut,
    SeenIn,
)
from app.api.spec import spec
from app.core.history import Actor
from app.core.scope import company_access
from app.services.company.companies import get_company
from app.services.records import finance
from app.services.work import approvals, policies

bp = Blueprint("control", __name__)
BASE = "/companies/<uuid:company_id>"
TAGS = ["Control"]


@bp.get(f"{BASE}/approvals")
@auth_required()
@company_access(role="owner")
@spec.validate(
    query=ApprovalListIn,
    resp=Response(HTTP_200=ApprovalListOut, HTTP_403=ErrorOut, HTTP_404=ErrorOut),
    tags=TAGS,
)
def list_approvals(company_id):
    """What employees asked for, newest first: the exact action, amount and cash left."""
    query: ApprovalListIn = request.context.query
    found = approvals.list_approvals(g.company_id, status=query.status)
    return ApprovalListOut(approvals=[ApprovalOut.model_validate(each) for each in found])


@bp.get(f"{BASE}/decisions")
@auth_required()
@company_access(role="owner")
@spec.validate(
    query=PageIn,
    resp=Response(HTTP_200=DecisionListOut, HTTP_403=ErrorOut, HTTP_404=ErrorOut),
    tags=TAGS,
)
def list_decisions(company_id):
    """Requests that were answered, or closed in another way, the latest answer first."""
    query: PageIn = request.context.query
    page = approvals.past_decisions(g.company_id, cursor=query.cursor, limit=query.limit)
    return DecisionListOut(
        decisions=[ApprovalOut.model_validate(each) for each in page.items],
        next_cursor=page.next_cursor,
    )


@bp.post(f"{BASE}/approvals/<uuid:approval_id>/decide")
@auth_required()
@company_access(role="owner")
@spec.validate(
    json=DecideIn,
    resp=Response(
        HTTP_200=ApprovalOut,
        HTTP_403=ErrorOut,
        HTTP_404=ErrorOut,
        HTTP_409=ErrorOut,
        HTTP_422=ErrorOut,
    ),
    tags=TAGS,
)
def decide(company_id, approval_id):
    """Approve, reject or change. Only "approve" does something, and only once.

    The answer can be "outdated": the records changed, so nothing was done.
    """
    body: DecideIn = request.context.json
    approval = approvals.decide(
        g.company_id,
        approval_id,
        body.decision,
        reason=body.reason,
        actor=Actor.for_user(current_user),
    )
    return ApprovalOut.model_validate(approval)


@bp.get(f"{BASE}/approvals/told")
@auth_required()
@company_access(role="owner")
@spec.validate(
    resp=Response(HTTP_200=ApprovalListOut, HTTP_403=ErrorOut, HTTP_404=ErrorOut), tags=TAGS
)
def list_told(company_id):
    """What was done without asking and what the owner has not seen yet, newest first."""
    found = approvals.done_and_told(g.company_id)
    return ApprovalListOut(approvals=[ApprovalOut.model_validate(each) for each in found])


@bp.post(f"{BASE}/approvals/told/seen")
@auth_required()
@company_access(role="owner")
@spec.validate(
    json=SeenIn,
    resp=Response(HTTP_200=ApprovalListOut, HTTP_403=ErrorOut, HTTP_404=ErrorOut),
    tags=TAGS,
)
def see_told(company_id):
    """The owner read these. The answer is what is left to read."""
    body: SeenIn = request.context.json
    approvals.mark_seen(g.company_id, body.approval_ids, actor=Actor.for_user(current_user))
    found = approvals.done_and_told(g.company_id)
    return ApprovalListOut(approvals=[ApprovalOut.model_validate(each) for each in found])


@bp.get(f"{BASE}/policies")
@auth_required()
@company_access(role="owner")
@spec.validate(
    resp=Response(HTTP_200=PolicyListOut, HTTP_403=ErrorOut, HTTP_404=ErrorOut), tags=TAGS
)
def list_policies(company_id):
    """The owner's rules, and the actions they can be made for. Without a rule the owner is
    always asked."""
    found = policies.list_rules(g.company_id)
    return PolicyListOut(
        policies=[PolicyOut.model_validate(each) for each in found],
        actions=[
            ActionOut.model_validate(action) for action in policies.actions_with_rules(g.company_id)
        ],
        currency=get_company(g.company_id).currency,
    )


@bp.put(f"{BASE}/policies")
@auth_required()
@company_access(role="owner")
@spec.validate(
    json=PolicyIn,
    resp=Response(HTTP_200=PolicyOut, HTTP_403=ErrorOut, HTTP_404=ErrorOut, HTTP_422=ErrorOut),
    tags=TAGS,
)
def set_policy(company_id):
    """Make or replace one rule. Waiting requests that it forbids are closed."""
    body: PolicyIn = request.context.json
    policies.check_no_jump(body.applies_to, body.rule)
    policy = policies.set_rule(
        g.company_id, **body.model_dump(), actor=Actor.for_user(current_user)
    )
    return PolicyOut.model_validate(policy)


class KeepInHandIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    amount_minor: int = Field(ge=0, description="Whole paise; 0 means nothing is kept")


class KeepInHandOut(BaseModel):
    amount_minor: int
    currency: str


@bp.get(f"{BASE}/keep-in-hand")
@auth_required()
@company_access(role="owner")
@spec.validate(
    resp=Response(HTTP_200=KeepInHandOut, HTTP_403=ErrorOut, HTTP_404=ErrorOut), tags=TAGS
)
def read_keep_in_hand(company_id):
    """The amount the owner always keeps in hand."""
    company = get_company(g.company_id)
    return KeepInHandOut(amount_minor=finance.keep_in_hand(company), currency=company.currency)


@bp.put(f"{BASE}/keep-in-hand")
@auth_required()
@company_access(role="owner")
@spec.validate(
    json=KeepInHandIn,
    resp=Response(HTTP_200=KeepInHandOut, HTTP_403=ErrorOut, HTTP_404=ErrorOut, HTTP_422=ErrorOut),
    tags=TAGS,
)
def set_keep_in_hand(company_id):
    """Orders that would leave less than this are always asked, whatever the rules allow."""
    body: KeepInHandIn = request.context.json
    finance.set_keep_in_hand(g.company_id, body.amount_minor, actor=Actor.for_user(current_user))
    company = get_company(g.company_id)
    return KeepInHandOut(amount_minor=finance.keep_in_hand(company), currency=company.currency)
