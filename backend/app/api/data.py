"""The data of a company: take it with you, or delete everything (S15-05). Owner only."""

from flask import Blueprint, Response, g
from flask import request as flask_request
from flask_security import auth_required, current_user
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from app.core.errors import ValidationFailedError
from app.core.history import Actor, audit
from app.core.scope import company_access
from app.core.transaction import transaction
from app.services.accounts import data_delete, data_export
from app.services.company import companies as companies_service

bp = Blueprint("data", __name__)


class DeleteIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=200)


@bp.get("/companies/<uuid:company_id>/export")
@auth_required()
@company_access(role="owner")
def export(company_id):
    """A zip of CSV files. Writing it leaves a row in the history."""
    with transaction():
        audit(g.company_id, "data.exported", actor=Actor.for_user(current_user))
    body = data_export.build(g.company_id, current_user.id)
    name = companies_service.get_company(g.company_id).name
    safe = "".join(c if c.isalnum() else "-" for c in name).strip("-").lower() or "company"
    return Response(
        body,
        mimetype="application/zip",
        headers={"Content-Disposition": f'attachment; filename="{safe}-data.zip"'},
    )


@bp.post("/companies/<uuid:company_id>/delete-everything")
@auth_required()
@company_access(role="owner")
def delete_everything(company_id):
    """All rows of this company go, when its name is typed. It cannot be undone."""
    try:
        body = DeleteIn.model_validate(flask_request.get_json(silent=True) or {})
    except ValidationError as error:
        raise ValidationFailedError("Write the name of the company.") from error
    counts = data_delete.delete_company(
        g.company_id, owner_id=current_user.id, typed_name=body.name
    )
    return {"deleted": True, "rows": sum(counts.values())}
