"""The owner's agreement that an AI service may read what is in the company (decision D68)."""

from flask import Blueprint, g, request
from flask_security import auth_required, current_user
from spectree import Response

from app.api.schemas import AgreementIn, AgreementOut, ErrorOut
from app.api.spec import spec
from app.core.history import Actor
from app.core.scope import company_access
from app.services import agreement

bp = Blueprint("agreement", __name__)
PATH = "/companies/<uuid:company_id>/ai-agreement"
TAGS = ["AI agreement"]


def _out(state: agreement.Agreement) -> AgreementOut:
    return AgreementOut.model_validate(state)


@bp.get(PATH)
@auth_required()
@company_access(role="owner")
@spec.validate(
    resp=Response(HTTP_200=AgreementOut, HTTP_403=ErrorOut, HTTP_404=ErrorOut), tags=TAGS
)
def get_agreement(company_id):
    """Which AI service asks for it, what it does with the data, and whether the owner agreed."""
    return _out(agreement.agreement_of(g.company_id))


@bp.put(PATH)
@auth_required()
@company_access(role="owner")
@spec.validate(
    json=AgreementIn,
    resp=Response(
        HTTP_200=AgreementOut,
        HTTP_403=ErrorOut,
        HTTP_404=ErrorOut,
        HTTP_409=ErrorOut,
        HTTP_422=ErrorOut,
    ),
    tags=TAGS,
)
def set_agreement(company_id):
    """Agree, or take it back. From the next call on, the AI service is asked or not asked."""
    body: AgreementIn = request.context.json
    actor = Actor.for_user(current_user)
    if body.agreed:
        return _out(agreement.agree(g.company_id, body.version, actor=actor))
    return _out(agreement.withdraw(g.company_id, actor=actor))
