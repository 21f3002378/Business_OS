"""Contacts: create, change, pause and archive. Never deleted (plan/conventions.md)."""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import select

from app.core.errors import AppError, NotFoundError, ValidationFailedError
from app.core.extra_fields import clean_extra_fields
from app.core.hide import hide_contact_details, hide_names
from app.core.history import Actor, audit, emit_event
from app.core.pagination import Page, paginate
from app.core.scope import scoped
from app.core.transaction import transaction
from app.extensions import db
from app.models.contact import CONTACT_KINDS, CONTACT_STATUSES, Contact
from app.services.company.companies import get_company, origin_for

_IN_OTHER_WORDS = {"supplier": "a supplier", "partner": "a partner"}
_TEXT_LIMITS = {"name": 120, "email": 254, "phone": 32, "notes": 5000}


def _clean_text(field: str, value: str | None) -> str | None:
    value = (value or "").strip() or None
    if value is not None and len(value) > _TEXT_LIMITS[field]:
        raise ValidationFailedError(
            f"The {field} is too long (at most {_TEXT_LIMITS[field]} characters).",
            fields=[{"field": field, "message": "Too long."}],
        )
    return value


def _clean_name(value: str | None) -> str:
    name = _clean_text("name", value)
    if name is None:
        raise ValidationFailedError(
            "A contact needs a name.", fields=[{"field": "name", "message": "Enter a name."}]
        )
    return name


def create_contact(
    company_id: uuid.UUID,
    *,
    kind: str,
    name: str,
    actor: Actor,
    email: str | None = None,
    phone: str | None = None,
    notes: str | None = None,
    extra: dict[str, Any] | None = None,
) -> Contact:
    if kind not in CONTACT_KINDS:
        raise ValidationFailedError(f"A contact is one of: {', '.join(CONTACT_KINDS)}.")
    with transaction():
        company = get_company(company_id)
        contact = Contact(
            id=uuid.uuid4(),
            company_id=company.id,
            kind=kind,
            name=_clean_name(name),
            email=_clean_text("email", email),
            phone=_clean_text("phone", phone),
            notes=_clean_text("notes", notes),
            status="active",
            attributes=clean_extra_fields(company, "contact", extra),
            data_origin=origin_for(company, actor),
        )
        db.session.add(contact)
        db.session.flush()
        _record(contact, "contact.created", actor, {"kind": kind, "name": contact.name})
    return contact


def update_contact(
    company_id: uuid.UUID,
    contact_id: uuid.UUID,
    *,
    actor: Actor,
    changes: dict[str, Any] | None = None,
    extra: dict[str, Any] | None = None,
) -> Contact:
    """Change name, email, phone or notes, and extra fields (``None`` clears one)."""
    unknown = set(changes or {}) - set(_TEXT_LIMITS)
    if unknown:
        raise ValidationFailedError(f"These details cannot be changed: {', '.join(unknown)}.")
    with transaction():
        contact = get_contact(company_id, contact_id)
        for field, value in (changes or {}).items():
            cleaned = _clean_name(value) if field == "name" else _clean_text(field, value)
            setattr(contact, field, cleaned)
        if extra:
            cleaned_extra = clean_extra_fields(get_company(company_id), "contact", extra)
            kept = {key: value for key, value in contact.attributes.items() if key not in extra}
            contact.attributes = kept | cleaned_extra
        changed = sorted([*(changes or {}), *(extra or {})])
        _record(contact, "contact.updated", actor, {"changed": changed})
    return contact


def set_contact_status(
    company_id: uuid.UUID, contact_id: uuid.UUID, status: str, *, actor: Actor
) -> Contact:
    """Make a contact active, paused (no new orders) or archived (kept for the records)."""
    if status not in CONTACT_STATUSES:
        raise ValidationFailedError(f"A contact is one of: {', '.join(CONTACT_STATUSES)}.")
    with transaction():
        contact = get_contact(company_id, contact_id)
        previous = contact.status
        if previous != status:
            contact.status = status
            details = {"from": previous, "to": status}
            _record(contact, "contact.status_changed", actor, details)
    return contact


def get_contact(company_id: uuid.UUID, contact_id: uuid.UUID) -> Contact:
    contact = db.session.scalar(scoped(Contact, company_id).where(Contact.id == contact_id))
    if contact is None:
        raise NotFoundError("We could not find that contact.", code="contact_not_found")
    return contact


def contact_names(company_id: uuid.UUID, ids: set[uuid.UUID | None]) -> dict[uuid.UUID, str]:
    """Names for a list of records that only hold contact ids."""
    rows = db.session.execute(
        select(Contact.id, Contact.name).where(
            Contact.company_id == company_id, Contact.id.in_(ids - {None})
        )
    )
    return {contact_id: name for contact_id, name in rows}


def without_people(company_id: uuid.UUID, text: str) -> str:
    """A text as a model may read it: no phone numbers, email addresses or names of contacts
    (decision D27)."""
    names = {
        contact.name: _IN_OTHER_WORDS.get(contact.kind, "a customer")
        for contact in db.session.scalars(scoped(Contact, company_id))
    }
    return hide_names(hide_contact_details(text), names)


def get_contact_for_order(
    company_id: uuid.UUID, contact_id: uuid.UUID, kinds: tuple[str, ...]
) -> Contact:
    """A contact that a new order may use: the right kind, not paused or archived."""
    contact = get_contact(company_id, contact_id)
    if contact.kind not in kinds:
        raise ValidationFailedError(f"{contact.name} is not a {' or '.join(kinds)}.")
    if contact.status != "active":
        raise AppError(
            f"{contact.name} is {contact.status}, so new orders are not possible.",
            code="contact_not_active",
            status=409,
        )
    return contact


def list_contacts(
    company_id: uuid.UUID,
    *,
    kind: str | None = None,
    status: str | None = None,
    cursor: str | None = None,
    limit: int | None = None,
) -> Page:
    query = scoped(Contact, company_id)
    if kind:
        query = query.where(Contact.kind == kind)
    if status:
        query = query.where(Contact.status == status)
    return paginate(query, [Contact.name, Contact.id], cursor=cursor, limit=limit)


def _record(contact: Contact, action: str, actor: Actor, details: dict[str, Any]) -> None:
    audit(
        contact.company_id,
        action,
        actor=actor,
        target_type="contact",
        target_id=contact.id,
        details=details,
    )
    emit_event(contact.company_id, action, {"contact_id": contact.id, **details})
