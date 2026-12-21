"""Company workspaces: create one, read one."""

from flask import Blueprint, g, request
from flask_security import auth_required, current_user
from spectree import Response

from app.api.schemas import CompanyOut, CreateCompanyIn, ErrorOut
from app.api.spec import spec
from app.core.history import Actor
from app.core.scope import company_access
from app.engine.packs import enabled_packs
from app.models.company import Company
from app.services.company import companies as companies_service
from app.services.company import samples

bp = Blueprint("companies", __name__)


def company_out(company: Company, role: str) -> CompanyOut:
    return CompanyOut(
        id=company.id,
        name=company.name,
        template_key=company.template_key,
        template_version=company.template_version,
        is_sample=company.is_sample,
        packs=enabled_packs(company.id),
        timezone=company.timezone,
        currency=company.currency,
        role=role,
        created_at=company.created_at,
        archived_at=company.archived_at,
    )


@bp.post("/companies")
@auth_required()
@spec.validate(
    json=CreateCompanyIn,
    resp=Response(HTTP_201=CompanyOut, HTTP_401=ErrorOut, HTTP_422=ErrorOut),
    tags=["Companies"],
)
def create_company():
    """Create a company from a template. The caller becomes its owner."""
    body: CreateCompanyIn = request.context.json
    company = companies_service.create_company(
        owner_id=current_user.id,
        name=body.name,
        template_key=body.template_key,
        is_sample=body.is_sample,
        actor=Actor.for_user(current_user),
    )
    if body.is_sample:
        # A ready-made sample is not an empty shell: records, team and chat come at once
        samples.fill_ready_sample(company, actor=Actor.for_user(current_user))
    return company_out(company, role="owner"), 201


@bp.get("/companies/<uuid:company_id>")
@auth_required()
@company_access(role="staff")
@spec.validate(resp=Response(HTTP_200=CompanyOut, HTTP_404=ErrorOut), tags=["Companies"])
def get_company(company_id):
    company = companies_service.get_company(g.company_id)
    return company_out(company, role=g.company_role)


def _set_archived(archived: bool) -> CompanyOut:
    company = companies_service.set_archived(
        g.company_id, archived, actor=Actor.for_user(current_user)
    )
    return company_out(company, role=g.company_role)


@bp.post("/companies/<uuid:company_id>/archive")
@auth_required()
@company_access(role="owner", when_archived=True)
@spec.validate(
    resp=Response(HTTP_200=CompanyOut, HTTP_403=ErrorOut, HTTP_404=ErrorOut), tags=["Companies"]
)
def archive_company(company_id):
    """Hide a company and stop its employees. Nothing is deleted."""
    return _set_archived(True)


@bp.post("/companies/<uuid:company_id>/restore")
@auth_required()
@company_access(role="owner", when_archived=True)
@spec.validate(
    resp=Response(HTTP_200=CompanyOut, HTTP_403=ErrorOut, HTTP_404=ErrorOut), tags=["Companies"]
)
def restore_company(company_id):
    """Bring an archived company back. Its schedules go on from now."""
    return _set_archived(False)
