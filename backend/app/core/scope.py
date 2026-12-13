"""Company isolation.

Every route with ``<company_id>`` in its URL uses ``@company_access``: it loads the
user's membership, refuses anyone else with 404 (the same answer as for a company that
does not exist), and sets ``g.company_id``. Queries then go through ``scoped(Model)``.
"""

from __future__ import annotations

import uuid
from collections.abc import Callable
from functools import wraps
from typing import Any

from flask import g, request
from flask_security import current_user
from sqlalchemy import Select, select

from app.core.errors import AppError, ForbiddenError, NotFoundError, UnauthenticatedError
from app.extensions import db
from app.models.company import Company, Membership

ROLE_RANK = {"staff": 1, "owner": 2}

COMPANY_NOT_FOUND = "We could not find that company."
READ_ONLY = ("GET", "HEAD", "OPTIONS")


def company_access(
    role: str = "staff", *, when_archived: bool = False, draft: bool = False
) -> Callable:
    """Require membership of the company in the URL, with at least ``role``.

    An archived company can be read but not changed, except by routes that say
    ``when_archived``. While a company is only a draft, nothing but the routes that say
    ``draft`` answers.
    """
    if role not in ROLE_RANK:
        raise ValueError(f"Unknown company role {role!r}")

    def decorator(view: Callable) -> Callable:
        @wraps(view)
        def wrapper(*args: Any, **kwargs: Any):
            if not current_user.is_authenticated:
                raise UnauthenticatedError()
            company_id = kwargs.get("company_id")
            if not isinstance(company_id, uuid.UUID):
                raise NotFoundError(COMPANY_NOT_FOUND, code="company_not_found")
            found = db.session.execute(
                select(Membership, Company.archived_at, Company.draft)
                .join(Company, Company.id == Membership.company_id)
                .where(
                    Membership.company_id == company_id,
                    Membership.user_id == current_user.id,
                )
            ).one_or_none()
            if found is None:
                raise NotFoundError(COMPANY_NOT_FOUND, code="company_not_found")
            membership, archived_at, is_draft = found
            if ROLE_RANK[membership.role] < ROLE_RANK[role]:
                raise ForbiddenError("Only the company owner can do this.")
            if is_draft and not draft:
                raise AppError(
                    "This company is not created yet.", code="company_is_draft", status=409
                )
            if archived_at and request.method not in READ_ONLY and not when_archived:
                raise AppError(
                    "This company is archived. Bring it back first.",
                    code="company_archived",
                    status=409,
                )
            g.company_id = membership.company_id
            g.company_role = membership.role
            return view(*args, **kwargs)

        wrapper.company_access_role = role  # type: ignore[attr-defined]
        return wrapper

    return decorator


def has_company_access(view: Callable) -> bool:
    """True if ``view`` (or anything it wraps) is protected by ``@company_access``."""
    seen: set[int] = set()
    current: Callable | None = view
    while current is not None and id(current) not in seen:
        if getattr(current, "company_access_role", None):
            return True
        seen.add(id(current))
        current = getattr(current, "__wrapped__", None)
    return False


def scoped(model: Any, company_id: uuid.UUID | None = None) -> Select:
    """``select(model)`` limited to one company.

    Routes rely on ``g.company_id`` from ``@company_access``; services, workers and CLI
    commands pass ``company_id`` explicitly.
    """
    if company_id is None:
        company_id = g.get("company_id")
    if company_id is None:
        raise RuntimeError(
            "scoped() needs a company: use it inside a @company_access route "
            "or pass company_id explicitly."
        )
    return select(model).where(model.company_id == company_id)
