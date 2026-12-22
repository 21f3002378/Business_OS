"""The owner's agreement that an AI service may read a real company (decision D68).

Off at the start. It belongs to one service and one version of its text: when the service or the
text changes, the owner is asked again. The gateway looks at it before every single call.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy import select

from app.core.errors import AppError
from app.core.history import Actor, audit, emit_event
from app.core.transaction import transaction
from app.engine.data_rule import Terms, has_agreed, terms_to_agree_with
from app.extensions import db
from app.models.company import AI_AGREEMENT, SPEECH_AGREEMENT, SPEECH_VERSION, Company
from app.services.company.companies import get_company


@dataclass(frozen=True)
class Agreement:
    # False for a sample company, and when no service in use asks for it
    needed: bool
    agreed: bool
    agreed_at: datetime | None
    terms: Terms | None


def agreement_of(company_id: uuid.UUID) -> Agreement:
    company = get_company(company_id)
    terms = terms_to_agree_with()
    if company.is_sample or terms is None:
        return Agreement(needed=False, agreed=False, agreed_at=None, terms=None)
    agreed = has_agreed(company.settings, terms.provider, terms.version)
    at = datetime.fromisoformat(company.settings[AI_AGREEMENT]["at"]) if agreed else None
    return Agreement(needed=True, agreed=agreed, agreed_at=at, terms=terms)


def agree(company_id: uuid.UUID, version: int, *, actor: Actor) -> Agreement:
    """``version`` is the text that the owner has read. Twice changes nothing."""
    with transaction():
        company = _lock(company_id)
        now = agreement_of(company_id)
        if not now.needed:
            raise AppError(
                "There is nothing to agree to here.", code="agreement_not_needed", status=409
            )
        if version != now.terms.version:
            raise AppError(
                "This text has changed in the meantime. Please read it again.",
                code="text_changed",
                status=409,
            )
        if now.agreed:
            return now
        record(company, now.terms, actor)
    return agreement_of(company_id)


def record(company: Company, terms: Terms, actor: Actor) -> None:
    """Write the owner's yes into the company's settings, with its audit row and event.

    Only for a real company, inside the caller's transaction. Nothing is raised here that
    would break an outer transaction.
    """
    about = {"provider": terms.provider, "version": terms.version}
    at = datetime.now(UTC).isoformat()
    company.settings = company.settings | {AI_AGREEMENT: about | {"by": str(actor.id), "at": at}}
    _note(company, "company.ai_agreement_given", about, actor)


def withdraw(company_id: uuid.UUID, *, actor: Actor) -> Agreement:
    with transaction():
        company = _lock(company_id)
        before = company.settings.get(AI_AGREEMENT)
        if before:
            company.settings = {
                key: value for key, value in company.settings.items() if key != AI_AGREEMENT
            }
            about = {"provider": before["provider"], "version": before["version"]}
            _note(company, "company.ai_agreement_withdrawn", about, actor)
    return agreement_of(company_id)


def _lock(company_id: uuid.UUID) -> Company:
    get_company(company_id)
    return db.session.scalars(
        select(Company)
        .where(Company.id == company_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    ).one()


def _note(company: Company, action: str, details: dict, actor: Actor) -> None:
    db.session.flush()
    audit(
        company.id,
        action,
        actor=actor,
        target_type="company",
        target_id=company.id,
        details=details,
    )
    emit_event(company.id, action, details)


# --- Speaking and listening in a real company (S15-08) -----------------------------------------

SPEECH_TEXT = (
    "When you speak to the app, your browser sends the sound to the company that makes it: "
    "Google for Chrome and Edge, Apple for Safari. When the app reads aloud, the voice is made "
    "on your device. BusinessOS does not receive or keep the sound, only the words that you "
    "check and send. You can take this back at any time."
)


@dataclass(frozen=True)
class SpeechAgreement:
    needed: bool
    agreed: bool
    version: int
    text: str


def speech_of(company_id: uuid.UUID) -> SpeechAgreement:
    company = get_company(company_id)
    given = company.settings.get(SPEECH_AGREEMENT) or {}
    agreed = not company.is_sample and given.get("version") == SPEECH_VERSION
    return SpeechAgreement(not company.is_sample, agreed, SPEECH_VERSION, SPEECH_TEXT)


def agree_speech(company_id: uuid.UUID, version: int, *, actor: Actor) -> SpeechAgreement:
    with transaction():
        company = _lock(company_id)
        if company.is_sample:
            raise AppError(
                "There is nothing to agree to here.", code="agreement_not_needed", status=409
            )
        if version != SPEECH_VERSION:
            raise AppError(
                "This text has changed in the meantime. Please read it again.",
                code="text_changed",
                status=409,
            )
        if not speech_of(company_id).agreed:
            about = {"version": version}
            at = datetime.now(UTC).isoformat()
            company.settings = company.settings | {
                SPEECH_AGREEMENT: about | {"by": str(actor.id), "at": at}
            }
            _note(company, "company.speech_agreement_given", about, actor)
    return speech_of(company_id)


def withdraw_speech(company_id: uuid.UUID, *, actor: Actor) -> SpeechAgreement:
    with transaction():
        company = _lock(company_id)
        before = company.settings.get(SPEECH_AGREEMENT)
        if before:
            company.settings = {
                key: value for key, value in company.settings.items() if key != SPEECH_AGREEMENT
            }
            _note(
                company, "company.speech_agreement_withdrawn", {"version": before["version"]}, actor
            )
    return speech_of(company_id)
