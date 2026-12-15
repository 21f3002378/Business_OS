"""A notice on the phone when something waits for the owner (sprint 15, S15-07).

The notice says only "Something waits for you in <company>": no amount, no name of a person, no
words of an employee. Approving still happens in the app (D81), never from the notice. It is off
until the owner switches it on, and off for everybody until the server has its VAPID keys.
"""

from __future__ import annotations

import json
import logging
import uuid
from typing import Any

from flask import current_app
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select

from app.core.transaction import after_commit, transaction
from app.extensions import db
from app.models.company import Company, Membership
from app.models.push import PushSubscription

logger = logging.getLogger(__name__)
SEND_NOTICE = "businessos.send_notice"
BACKGROUND = "background"


class Keys(BaseModel):
    p256dh: str = Field(min_length=10, max_length=200)
    auth: str = Field(min_length=4, max_length=100)


class SubscriptionIn(BaseModel):
    """What the browser gives (``PushSubscription.toJSON()``)."""

    model_config = ConfigDict(extra="ignore")

    endpoint: str = Field(min_length=10, max_length=2000, pattern=r"^https://")
    keys: Keys


def configured() -> bool:
    config = current_app.config
    return bool(config.get("VAPID_PUBLIC_KEY") and config.get("VAPID_PRIVATE_KEY"))


def public_key() -> str | None:
    return current_app.config.get("VAPID_PUBLIC_KEY") if configured() else None


def text_for(company_name: str) -> str:
    """The whole text of the notice: no amounts, no names but the company's own."""
    return f"Something waits for you in {company_name}"


def is_on(user_id: int) -> bool:
    return (
        db.session.scalar(
            select(PushSubscription.id)
            .where(PushSubscription.user_id == user_id, PushSubscription.active.is_(True))
            .limit(1)
        )
        is not None
    )


def subscribe(user_id: int, body: SubscriptionIn) -> None:
    with transaction():
        found = db.session.scalar(
            select(PushSubscription).where(PushSubscription.endpoint == body.endpoint)
        )
        if found is None:
            db.session.add(
                PushSubscription(
                    id=uuid.uuid4(),
                    user_id=user_id,
                    endpoint=body.endpoint,
                    p256dh=body.keys.p256dh,
                    auth=body.keys.auth,
                    active=True,
                )
            )
        else:
            # The same phone may now belong to another login: it follows the one who asked
            found.user_id, found.active = user_id, True
            found.p256dh, found.auth = body.keys.p256dh, body.keys.auth


def unsubscribe(user_id: int, endpoint: str | None = None) -> None:
    """Switch off one phone, or (without an endpoint) all of this login's phones."""
    with transaction():
        query = select(PushSubscription).where(PushSubscription.user_id == user_id)
        if endpoint:
            query = query.where(PushSubscription.endpoint == endpoint)
        for each in db.session.scalars(query):
            each.active = False


def notify_waiting(company_id: uuid.UUID) -> None:
    """Call inside the transaction that made the request: the job is sent after it commits."""
    if not configured():
        return
    after_commit(lambda: _send_job(company_id))


def _send_job(company_id: uuid.UUID) -> None:
    current_app.extensions["celery"].send_task(
        SEND_NOTICE, args=[str(company_id)], queue=BACKGROUND, retry=False
    )


def send_notice(company_id: uuid.UUID, *, push: Any | None = None) -> int:
    """Send the notice to every phone of the owners. Returns how many were sent."""
    if not configured():
        return 0
    push = push or _webpush
    company = db.session.get(Company, company_id)
    if company is None:
        return 0
    owners = select(Membership.user_id).where(
        Membership.company_id == company_id, Membership.role == "owner"
    )
    message = json.dumps({"title": "BusinessOS", "body": text_for(company.name), "url": "/"})
    sent = 0
    with transaction():
        subscriptions = db.session.scalars(
            select(PushSubscription).where(
                PushSubscription.user_id.in_(owners), PushSubscription.active.is_(True)
            )
        )
        for each in subscriptions:
            gone = push(
                {"endpoint": each.endpoint, "keys": {"p256dh": each.p256dh, "auth": each.auth}},
                message,
            )
            if gone:
                each.active = False
            else:
                sent += 1
    return sent


def _webpush(subscription: dict[str, Any], message: str) -> bool:
    """True when the phone is gone for good (the push service says 404 or 410)."""
    from pywebpush import WebPushException, webpush  # noqa: PLC0415

    config = current_app.config
    try:
        webpush(
            subscription_info=subscription,
            data=message,
            vapid_private_key=config["VAPID_PRIVATE_KEY"],
            vapid_claims={"sub": config["VAPID_SUBJECT"]},
            ttl=3600,
        )
    except WebPushException as error:
        status = getattr(error.response, "status_code", None)
        if status in (404, 410):
            return True
        # The address of the phone is a secret: log only that it failed
        logger.warning("A notice could not be sent (status %s)", status)
    return False
