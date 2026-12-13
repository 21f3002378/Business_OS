"""The customers, suppliers, clients and partners of one company (read-only, D23)."""

from flask import Blueprint, g, request
from flask_security import auth_required
from spectree import Response

from app.api.schemas import ContactListIn, ContactListOut, ContactOut, ErrorOut
from app.api.spec import spec
from app.core.scope import company_access
from app.services.contacts import list_contacts

bp = Blueprint("contacts", __name__)


@bp.get("/companies/<uuid:company_id>/contacts")
@auth_required()
@company_access(role="staff")
@spec.validate(
    query=ContactListIn,
    resp=Response(HTTP_200=ContactListOut, HTTP_404=ErrorOut),
    tags=["Contacts"],
)
def contacts(company_id):
    """Contacts by name."""
    query: ContactListIn = request.context.query
    page = list_contacts(
        g.company_id, kind=query.kind, status=query.status, cursor=query.cursor, limit=query.limit
    )
    return ContactListOut(
        contacts=[
            ContactOut(
                id=contact.id,
                kind=contact.kind,
                name=contact.name,
                email=contact.email,
                phone=contact.phone,
                status=contact.status,
                details=contact.attributes,
            )
            for contact in page.items
        ],
        next_cursor=page.next_cursor,
    )
