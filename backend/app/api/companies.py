"""Company workspaces: create one, read one."""

from flask import Blueprint, g, request
from flask_security import auth_required, current_user
from spectree import Response

from app.api.schemas import CompanyOut, CreateCompanyIn, ErrorOut
from app.api.spec import spec
from app.core.history import Actor
from app.core.packs import enabled_packs
from app.core.scope import company_access
from app.models.company import Company
from app.services import companies as companies_service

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
    return company_out(company, role="owner"), 201


@bp.get("/companies/<uuid:company_id>")
@auth_required()
@company_access(role="staff")
@spec.validate(resp=Response(HTTP_200=CompanyOut, HTTP_404=ErrorOut), tags=["Companies"])
def get_company(company_id):
    company = companies_service.get_company(g.company_id)
    return company_out(company, role=g.company_role)
