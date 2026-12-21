"""GET /api/v1/me: the logged-in user and the companies they belong to."""

from dataclasses import asdict

from flask import Blueprint, request
from flask_security import auth_required, current_user
from pydantic import BaseModel, ConfigDict, Field
from spectree import Response

from app.api.schemas import DraftOut, ErrorOut, LanguageIn, MembershipOut, MeOut, UserOut
from app.api.spec import spec
from app.core.transaction import transaction
from app.services.accounts import admin_access, app_settings, owner_logins
from app.services.company.companies import list_memberships
from app.services.work.drafts import list_drafts

bp = Blueprint("account", __name__)


@bp.get("/me")
@auth_required()
@spec.validate(resp=Response(HTTP_200=MeOut, HTTP_401=ErrorOut), tags=["Account"])
def me():
    memberships = list_memberships(current_user.id)
    return MeOut(
        user=UserOut(id=current_user.id, email=current_user.email, language=current_user.language),
        is_admin=admin_access.has_role(current_user),
        notice=str(app_settings.get("notice") or ""),
        memberships=[MembershipOut(**asdict(membership)) for membership in memberships],
        drafts=[DraftOut.model_validate(draft) for draft in list_drafts(current_user.id)],
    )


@bp.put("/me/language")
@auth_required()
@spec.validate(
    json=LanguageIn, resp=Response(HTTP_200=UserOut, HTTP_401=ErrorOut), tags=["Account"]
)
def set_language():
    """The language of the daily pages for this login: English or Hindi."""
    body: LanguageIn = request.context.json
    with transaction():
        current_user.language = body.language
    return UserOut(id=current_user.id, email=current_user.email, language=current_user.language)


class RegisterIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=1, max_length=200)


@bp.get("/register/open")
def registration_open():
    """Does the login page offer "make your own login"? Anybody may ask."""
    return {"open": bool(app_settings.get("registration_open"))}


@bp.post("/register")
def register():
    """An owner makes their own login while registration is open. Then they log in as usual."""
    body = RegisterIn.model_validate(request.get_json(silent=True) or {})
    user = owner_logins.register(body.email, body.password)
    return {"email": user.email}
