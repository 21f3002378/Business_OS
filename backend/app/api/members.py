"""One employee: what it does, may use and when it works."""

from flask import Blueprint, g
from flask_security import auth_required
from spectree import Response

from app.api.schemas import ErrorOut, ProfileOut, RequestOut, WorkOut, WorkTimeOut
from app.api.spec import spec
from app.core.scope import company_access
from app.services.asking import contacts, requests_to
from app.services.profile import get_profile

bp = Blueprint("members", __name__)


@bp.get("/companies/<uuid:company_id>/members/<uuid:member_id>")
@auth_required()
@company_access(role="staff")
@spec.validate(resp=Response(HTTP_200=ProfileOut, HTTP_404=ErrorOut), tags=["Organization"])
def member_profile(company_id, member_id):
    """The employee's job description, in the words the owner reads."""
    profile = get_profile(g.company_id, member_id)
    return ProfileOut(
        member_id=profile.member.id,
        can_work=profile.can_work,
        mission=profile.mission,
        responsibilities=profile.responsibilities,
        out_of_scope=profile.out_of_scope,
        may_use=profile.may_use,
        work=[WorkOut.model_validate(work) for work in profile.work],
        contact_id=contacts(g.company_id)[profile.member.id].id,
        requests=[
            RequestOut(
                key=request.work.key, button=request.work.button, done_by_id=request.done_by.id
            )
            for request in requests_to(profile.member)
        ],
        works_when=[WorkTimeOut.model_validate(when) for when in profile.works_when],
    )
