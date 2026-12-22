"""The owner's yes before the sound of a real company goes to ElevenLabs (D68, D187).

It needs two things: the key in ``.env`` (Mohit's), and the owner's yes for this company. A
sample company has made-up sound and needs no yes. The line shown to the owner is in
``catalog/talk/media_consent.json`` and is shown only when the key is set.
"""

from __future__ import annotations

import json
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime

from flask import current_app

from app.core.errors import AppError
from app.core.history import Actor, audit, emit_event
from app.core.transaction import transaction
from app.engine.catalog.paths import catalog_file
from app.models.company import ELEVENLABS_AGREEMENT, Company
from app.services.company.companies import get_company

PROVIDER = "elevenlabs"


def _terms() -> dict:
    return json.loads(catalog_file("talk", "media_consent.json").read_text("utf-8"))[PROVIDER]


def key_is_set() -> bool:
    return bool(current_app.config.get("ELEVENLABS_API_KEY"))


@dataclass(frozen=True)
class Consent:
    needed: bool
    agreed: bool
    version: int | None
    line: str | None


def consent_of(company_id: uuid.UUID) -> Consent:
    company = get_company(company_id)
    if not key_is_set() or company.is_sample:
        return Consent(needed=False, agreed=False, version=None, line=None)
    terms = _terms()
    given = company.settings.get(ELEVENLABS_AGREEMENT) or {}
    return Consent(
        needed=True,
        agreed=given.get("version") == terms["version"],
        version=terms["version"],
        line=terms["line"],
    )


def may_send_sound(company_id: uuid.UUID) -> bool:
    """The key is set, and the owner agreed (or the company is a made-up sample). The yes of
    version 1 was about the sound for words and still counts for that."""
    if not key_is_set():
        return False
    company = get_company(company_id)
    if company.is_sample:
        return True
    given = company.settings.get(ELEVENLABS_AGREEMENT) or {}
    return int(given.get("version") or 0) >= _terms().get("sound_from_version", 1)


def may_send_voice(company_id: uuid.UUID) -> bool:
    """A voice sample may go to ElevenLabs: the key, and the owner's yes to the text that names
    voice copies (D244), or a made-up sample company."""
    if not key_is_set():
        return False
    company = get_company(company_id)
    return company.is_sample or consent_of(company_id).agreed


def agree(company_id: uuid.UUID, version: int, *, actor: Actor) -> Consent:
    with transaction():
        now = consent_of(company_id)
        if not now.needed:
            raise AppError(
                "There is nothing to agree to here.", code="agreement_not_needed", status=409
            )
        if version != now.version:
            raise AppError(
                "This text has changed in the meantime. Please read it again.",
                code="text_changed",
                status=409,
            )
        company = get_company(company_id)
        about = {"provider": PROVIDER, "version": version}
        at = datetime.now(UTC).isoformat()
        company.settings = company.settings | {
            ELEVENLABS_AGREEMENT: about | {"by": str(actor.id), "at": at}
        }
        _note(company, "company.elevenlabs_agreement_given", about, actor)
    return consent_of(company_id)


def withdraw(company_id: uuid.UUID, *, actor: Actor) -> Consent:
    with transaction():
        company = get_company(company_id)
        before = company.settings.get(ELEVENLABS_AGREEMENT)
        if before:
            company.settings = {
                key: value for key, value in company.settings.items() if key != ELEVENLABS_AGREEMENT
            }
            _note(company, "company.elevenlabs_agreement_withdrawn", {"provider": PROVIDER}, actor)
    return consent_of(company_id)


def _note(company: Company, action: str, details: dict, actor: Actor) -> None:
    audit(
        company.id,
        action,
        actor=actor,
        target_type="company",
        target_id=company.id,
        details=details,
    )
    emit_event(company.id, action, details)
