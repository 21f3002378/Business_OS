"""Delete everything of one company, when its owner asks (S15-05).

This is the second exception to "records are never deleted" (the first is the talk, D102).
All rows of the company go, with its talk and notes. What stays: the book of credits (the money
entries of the owner, with the company and the work taken out of them), and one row of the
admin log with counts and no names.
"""

from __future__ import annotations

import uuid

from sqlalchemy import delete, func, select, update

from app.core.errors import AppError, ValidationFailedError
from app.core.transaction import transaction
from app.extensions import db
from app.models.admin import AdminLog
from app.models.company import Company
from app.models.credits import CreditEntry
from app.services import admin_log
from app.services.data_export import company_tables

ACTION = "company.deleted_by_owner"


def delete_company(company_id: uuid.UUID, *, owner_id: int, typed_name: str) -> dict[str, int]:
    """Returns how many rows went from each table. The name must be typed exactly."""
    company = db.session.get(Company, company_id)
    if company is None:
        raise AppError("We could not find that company.", code="not_found", status=404)
    if typed_name.strip() != company.name:
        raise ValidationFailedError(
            "Write the name of the company exactly as it stands, to delete everything.",
            fields=[{"field": "name", "message": "This is not the name of the company."}],
        )
    counts: dict[str, int] = {}
    with transaction():
        # The book of credits stays, without the company and the work
        db.session.execute(
            update(CreditEntry)
            .where(CreditEntry.company_id == company_id)
            .values(company_id=None, task_id=None)
        )
        # Rows that point at each other inside the company are let go of first
        _let_go_of_circles(company_id)
        for table in reversed(company_tables()):
            before = db.session.scalar(
                select(func.count()).select_from(table).where(table.c.company_id == company_id)
            )
            db.session.execute(delete(table).where(table.c.company_id == company_id))
            if before:
                counts[table.name] = before
        db.session.execute(delete(Company).where(Company.id == company_id))
        admin_log.write(
            owner_id,
            ACTION,
            target="company",
            target_id=company_id,
            details={"rows": counts, "total": sum(counts.values())},
        )
    return counts


def _let_go_of_circles(company_id: uuid.UUID) -> None:
    """A member points at its current job description and the job description at the member."""
    from app.models.org import Member

    db.session.execute(
        update(Member).where(Member.company_id == company_id).values(current_spec_id=None)
    )


def was_deleted(company_id: uuid.UUID) -> bool:
    return (
        db.session.scalar(
            select(AdminLog.id).where(
                AdminLog.action == ACTION, AdminLog.target_id == str(company_id)
            )
        )
        is not None
    )
