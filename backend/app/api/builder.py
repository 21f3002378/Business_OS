"""The Company Builder: describe a business, answer questions, look at the proposal, create.

A draft answers only here; every other route of a company refuses it.
"""

from flask import Blueprint, g, request
from flask_security import auth_required, current_user
from spectree import Response

from app.api.companies import company_out
from app.api.schemas import (
    AnswersIn,
    CompanyOut,
    CreateFromPlanIn,
    DescribeIn,
    ErrorOut,
    PlanOut,
    ProposalOut,
    QuestionOut,
    StartDraftIn,
    TermsOut,
)
from app.api.spec import spec
from app.core.history import Actor
from app.core.scope import company_access
from app.engine.data_rule import terms_to_agree_with
from app.services.company.builder import Chosen
from app.services.company.building_blocks import building_blocks
from app.services.work import drafts

bp = Blueprint("builder", __name__)
PLAN = "/companies/<uuid:company_id>/plan"
TAGS = ["Company Builder"]
CHANGED = Response(
    HTTP_200=PlanOut,
    HTTP_403=ErrorOut,
    HTTP_404=ErrorOut,
    HTTP_409=ErrorOut,
    HTTP_422=ErrorOut,
)


def _plan_out(company_id) -> PlanOut:
    seen = drafts.look_at(company_id)
    answers = seen.plan.answers or {}
    terms = None if seen.company.is_sample else terms_to_agree_with()
    return PlanOut(
        company_id=seen.company.id,
        head_name=building_blocks().head.name,
        state=seen.state,
        description=seen.plan.description,
        is_sample=seen.company.is_sample,
        by_hand=seen.plan.by_hand,
        ai_may_read=seen.ai_may_read,
        problem=seen.problem,
        ai_question=terms is not None,
        ai_terms=TermsOut.model_validate(terms) if terms is not None else None,
        questions=[
            QuestionOut(
                key=q.key,
                group=q.group,
                text=q.text,
                answer=answers.get(q.key),
                lines=list(q.lines),
            )
            for q in seen.questions
        ],
        proposal=ProposalOut.model_validate(seen.proposal) if seen.proposal else None,
    )


@bp.post("/company-drafts")
@auth_required()
@spec.validate(
    json=StartDraftIn,
    resp=Response(HTTP_200=PlanOut, HTTP_201=PlanOut, HTTP_401=ErrorOut, HTTP_422=ErrorOut),
    tags=TAGS,
)
def start_draft():
    """Describe a business. The same text again gives the draft that is open already (200)."""
    body: StartDraftIn = request.context.json
    company, is_new = drafts.start_draft(
        current_user.id,
        body.text,
        is_sample=body.is_sample,
        by_hand=body.by_hand,
        actor=Actor.for_user(current_user),
        ai_reads=body.ai_reads,
        terms_version=body.terms_version,
    )
    return _plan_out(company.id), 201 if is_new else 200


@bp.get("/company-drafts/terms")
@auth_required()
@spec.validate(resp=Response(HTTP_200=TermsOut, HTTP_204=None, HTTP_401=ErrorOut), tags=TAGS)
def first_question():
    """The text behind the first question of a real company. 204: no service asks for it."""
    terms = terms_to_agree_with()
    if terms is None:
        return "", 204
    return TermsOut.model_validate(terms).model_dump()


@bp.get(PLAN)
@auth_required()
@company_access(role="owner", draft=True)
@spec.validate(resp=Response(HTTP_200=PlanOut, HTTP_403=ErrorOut, HTTP_404=ErrorOut), tags=TAGS)
def look_at_plan(company_id):
    """How far it is: being read, questions, the proposal, or created."""
    return _plan_out(g.company_id)


@bp.post(f"{PLAN}/description")
@auth_required()
@company_access(role="owner", draft=True)
@spec.validate(json=DescribeIn, resp=CHANGED, tags=TAGS)
def describe_again(company_id):
    """Another description. What was read and answered before does not count any more."""
    drafts.describe_again(
        g.company_id, request.context.json.text, actor=Actor.for_user(current_user)
    )
    return _plan_out(g.company_id)


@bp.post(f"{PLAN}/by-hand")
@auth_required()
@company_access(role="owner", draft=True)
@spec.validate(resp=CHANGED, tags=TAGS)
def go_on_by_hand(company_id):
    """Tick the questions without any AI, for example when it is busy."""
    drafts.go_on_by_hand(g.company_id, actor=Actor.for_user(current_user))
    return _plan_out(g.company_id)


@bp.post(f"{PLAN}/answers")
@auth_required()
@company_access(role="owner", draft=True)
@spec.validate(json=AnswersIn, resp=CHANGED, tags=TAGS)
def answer(company_id):
    """Answer all open questions at once. Can be done again until the company is created."""
    drafts.answer(g.company_id, request.context.json.answers)
    return _plan_out(g.company_id)


@bp.post(f"{PLAN}/create")
@auth_required()
@company_access(role="owner", draft=True)
@spec.validate(
    json=CreateFromPlanIn,
    resp=Response(
        HTTP_200=CompanyOut,
        HTTP_403=ErrorOut,
        HTTP_404=ErrorOut,
        HTTP_409=ErrorOut,
        HTTP_422=ErrorOut,
    ),
    tags=TAGS,
)
def create(company_id):
    """Create the company from what is on the screen. A second time gives the same company."""
    body: CreateFromPlanIn = request.context.json
    company = drafts.create_from_draft(
        g.company_id, Chosen(**body.model_dump()), actor=Actor.for_user(current_user)
    )
    return company_out(company, role=g.company_role)


@bp.post(f"{PLAN}/throw-away")
@auth_required()
@company_access(role="owner", draft=True)
@spec.validate(
    resp=Response("HTTP_204", HTTP_403=ErrorOut, HTTP_404=ErrorOut, HTTP_409=ErrorOut), tags=TAGS
)
def throw_away(company_id):
    """The draft disappears. Nothing is deleted in the database."""
    drafts.throw_away(g.company_id, actor=Actor.for_user(current_user))
    return "", 204
