"""GET /api/v1/templates: company templates an owner can start from."""

from flask import Blueprint
from flask_security import auth_required
from spectree import Response

from app.api.schemas import ErrorOut, TemplateListOut, TemplateOut
from app.api.spec import spec
from app.services.company.templates import list_templates

bp = Blueprint("templates", __name__)


@bp.get("/templates")
@auth_required()
@spec.validate(resp=Response(HTTP_200=TemplateListOut, HTTP_401=ErrorOut), tags=["Companies"])
def templates():
    return TemplateListOut(
        templates=[
            TemplateOut(
                key=template.key,
                version=template.version,
                name=template.name,
                description=template.description,
            )
            for template in list_templates()
        ]
    )
