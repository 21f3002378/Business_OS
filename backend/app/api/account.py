"""GET /api/v1/me: the logged-in user and the companies they belong to."""

from dataclasses import asdict

from flask import Blueprint
from flask_security import auth_required, current_user
from spectree import Response

from app.api.schemas import ErrorOut, MembershipOut, MeOut, UserOut
from app.api.spec import spec
from app.services.companies import list_memberships

bp = Blueprint("account", __name__)


@bp.get("/me")
@auth_required()
@spec.validate(resp=Response(HTTP_200=MeOut, HTTP_401=ErrorOut), tags=["Account"])
def me():
    memberships = list_memberships(current_user.id)
    return MeOut(
        user=UserOut(id=current_user.id, email=current_user.email),
        memberships=[MembershipOut(**asdict(membership)) for membership in memberships],
    )
