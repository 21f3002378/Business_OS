"""Code picks the workflow of a video order (S38-08, D31).

When a quote of a video order is accepted, the kind of the order decides: a kind with a workflow
that the company has switched on starts that workflow about the order; any other kind goes to a
person who edits, as before. The model never chooses this."""

from __future__ import annotations

import uuid
from collections.abc import Mapping
from typing import Any

from app.core.history import emit_event
from app.core.scope import scoped
from app.extensions import db
from app.models.history import Event
from app.models.work import Workflow
from app.packs.client_work.models import Quote
from app.packs.client_work.orders import order_of
from app.packs.client_work.takers import register_taker
from app.packs.video import finding
from app.packs.video.brief import kind_of
from app.packs.video.kinds import get_kind

ACCEPTED = "video.order_accepted"


def workflow_for(company_id: uuid.UUID, enquiry_id: uuid.UUID) -> str | None:
    """The key of the workflow that makes this order, or None: a person edits it."""
    order = order_of(company_id, enquiry_id)
    kind = get_kind(kind_of(order.details)) if order else None
    if kind is None or kind.workflow is None:
        return None
    found = db.session.scalar(
        scoped(Workflow, company_id).where(
            Workflow.key == kind.workflow, Workflow.enabled.is_(True)
        )
    )
    return kind.workflow if found is not None else None


def takes(company_id: uuid.UUID, enquiry_id: uuid.UUID) -> bool:
    return workflow_for(company_id, enquiry_id) is not None


def on_quote_accepted(event: Event) -> None:
    """Say, about the order, which kind it is, so that the workflow of that kind may start."""
    quote = db.session.scalar(
        scoped(Quote, event.company_id).where(Quote.id == uuid.UUID(str(event.payload["id"])))
    )
    if quote is None:
        return
    key = workflow_for(event.company_id, quote.enquiry_id)
    if key is None:
        return
    order = order_of(event.company_id, quote.enquiry_id)
    emit_event(
        event.company_id,
        ACCEPTED,
        {"enquiry_id": str(quote.enquiry_id), "kind": kind_of(order.details if order else {})},
    )


def main_file_of(
    company_id: uuid.UUID, settings: Mapping[str, Any], parent: Mapping[str, str]
) -> dict[str, str]:
    """The subject of the child run that prepares the main talk of an order."""
    from app.engine.tools.media import store

    files = store.files_of(company_id, "order", uuid.UUID(parent["enquiry_id"]))
    main = finding.main_file(files)
    if main is None:
        from app.core.errors import AppError

        raise AppError("The order has no video file yet.", code="no_video", status=409)
    return {"file_id": str(main.id)}


register_taker(takes)
