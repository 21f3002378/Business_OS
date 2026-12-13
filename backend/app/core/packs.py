"""The pack contract (design-v3 section 3).

A capability pack adds tables, routes, extra-field record types and key numbers for
some industries. Packs import the core; the core never imports a pack. It only knows
what packs registered here (``app.packs.load_packs`` runs when the app starts).
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from functools import wraps

from flask import Blueprint, g
from sqlalchemy import select

from app.core.errors import NotFoundError
from app.core.key_numbers import KeyNumber, register_key_numbers
from app.extensions import db
from app.models.company import CompanyPack


@dataclass(frozen=True)
class Pack:
    key: str
    version: int
    blueprints: tuple[Blueprint, ...] = ()
    key_numbers: tuple[KeyNumber, ...] = ()
    # Record types whose extra fields a template may define
    record_types: tuple[str, ...] = ()


_packs: dict[str, Pack] = {}


def register_pack(pack: Pack) -> None:
    _packs[pack.key] = pack
    register_key_numbers(*pack.key_numbers)


def registered_packs() -> dict[str, Pack]:
    return dict(_packs)


def enabled_packs(company_id: uuid.UUID) -> list[str]:
    """Keys of the packs a company uses."""
    return list(
        db.session.scalars(
            select(CompanyPack.pack_key)
            .where(CompanyPack.company_id == company_id, CompanyPack.enabled)
            .order_by(CompanyPack.pack_key)
        )
    )


def pack_required(key: str):
    """Answer 404 when the company does not use the pack. Goes under @company_access."""

    def decorator(view):
        @wraps(view)
        def wrapper(*args, **kwargs):
            if key not in enabled_packs(g.company_id):
                raise NotFoundError("This company does not use this feature.", code="pack_not_used")
            return view(*args, **kwargs)

        return wrapper

    return decorator
