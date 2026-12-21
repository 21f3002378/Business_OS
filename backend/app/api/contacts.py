"""The customers, suppliers, clients and partners of one company (read-only, D23)."""

import uuid

from flask import Blueprint, g, request
from flask_security import auth_required
from pydantic import BaseModel
from spectree import Response

from app.api.schemas import ContactListIn, ContactListOut, ContactOut, ErrorOut
from app.api.spec import spec
from app.core.scope import company_access
from app.services.records.contacts import get_contact, list_contacts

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
                # Staff know whom the company deals with, not how to reach them (sprint 12)
                email=contact.email if g.company_role == "owner" else None,
                phone=contact.phone if g.company_role == "owner" else None,
                status=contact.status,
                details=contact.attributes if g.company_role == "owner" else {},
            )
            for contact in page.items
        ],
        next_cursor=page.next_cursor,
    )


class ContactPhoneOut(BaseModel):
    id: uuid.UUID
    name: str
    phone: str | None


@bp.get("/companies/<uuid:company_id>/contacts/<uuid:contact_id>")
@auth_required()
@company_access(role="owner")
@spec.validate(
    resp=Response(HTTP_200=ContactPhoneOut, HTTP_403=ErrorOut, HTTP_404=ErrorOut),
    tags=["Contacts"],
)
def contact(company_id, contact_id):
    """One contact with the phone number, for the owner: it fills in a WhatsApp link."""
    found = get_contact(g.company_id, contact_id)
    return ContactPhoneOut(id=found.id, name=found.name, phone=found.phone)
