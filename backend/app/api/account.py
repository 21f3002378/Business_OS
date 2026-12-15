"""GET /api/v1/me: the logged-in user and the companies they belong to."""

from dataclasses import asdict

from flask import Blueprint
from flask_security import auth_required, current_user
from spectree import Response

from app.api.schemas import DraftOut, ErrorOut, MembershipOut, MeOut, UserOut
from app.api.spec import spec
from app.services import admin_access, app_settings
from app.services.companies import list_memberships
from app.services.drafts import list_drafts

bp = Blueprint("account", __name__)


@bp.get("/me")
@auth_required()
@spec.validate(resp=Response(HTTP_200=MeOut, HTTP_401=ErrorOut), tags=["Account"])
def me():
    memberships = list_memberships(current_user.id)
    return MeOut(
        user=UserOut(id=current_user.id, email=current_user.email),
        is_admin=admin_access.has_role(current_user),
        notice=str(app_settings.get("notice") or ""),
        memberships=[MembershipOut(**asdict(membership)) for membership in memberships],
        drafts=[DraftOut.model_validate(draft) for draft in list_drafts(current_user.id)],
    )
