"""The owner asks the head of the company for a new AI employee, in one sentence."""

from flask import Blueprint, g, request
from flask_security import auth_required, current_user
from spectree import Response

from app.api.schemas import ErrorOut, HireIn, HiringOut, TaskOut
from app.api.spec import spec
from app.api.tasks import task_out
from app.core.history import Actor
from app.core.scope import company_access
from app.services.company.hiring import ask_to_hire, company_offers, who_hires

bp = Blueprint("hiring", __name__)
BASE = "/companies/<uuid:company_id>"
TAGS = ["Hiring"]


@bp.get(f"{BASE}/hiring")
@auth_required()
@company_access(role="owner")
@spec.validate(resp=Response(HTTP_200=HiringOut, HTTP_403=ErrorOut, HTTP_404=ErrorOut), tags=TAGS)
def hiring(company_id):
    """Whether this company can hire, and for which work."""
    head = who_hires(g.company_id)
    offers = company_offers(g.company_id) if head else {}
    return HiringOut(
        can_hire=head is not None,
        member_id=head.id if head else None,
        offers=[offer.for_owner for offer in offers.values()],
    )


@bp.post(f"{BASE}/hires")
@auth_required()
@company_access(role="owner")
@spec.validate(
    json=HireIn,
    resp=Response(
        HTTP_200=TaskOut,
        HTTP_201=TaskOut,
        HTTP_403=ErrorOut,
        HTTP_404=ErrorOut,
        HTTP_409=ErrorOut,
        HTTP_422=ErrorOut,
    ),
    tags=TAGS,
)
def ask_for_someone(company_id):
    """Nobody is hired by this. It leads to a request with the job description, or to the
    reason why nobody can be hired for it. The same open wish gives the same task (200)."""
    body: HireIn = request.context.json
    task, is_new = ask_to_hire(g.company_id, body.wish, actor=Actor.for_user(current_user))
    return task_out(task), 201 if is_new else 200
