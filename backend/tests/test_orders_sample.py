"""S34-03: ``demo-fresh --template studio`` makes a sample studio with an order at every point,
twice without errors, through the real services and with no real model."""

import pytest
from sqlalchemy import select

from app.cli.demo import make_orders_sample
from app.extensions import db
from app.models.company import Company
from app.models.work import Task
from app.packs.client_work import pieces
from app.packs.client_work.models import (
    Delivery,
    Enquiry,
    JobBrief,
    OrderDetail,
    Quote,
)
from app.scenarios import client_orders
from app.services.company.companies import BEING_MADE


def _by_text(company_id, start):
    return db.session.scalars(
        select(Enquiry).where(Enquiry.company_id == company_id, Enquiry.text == start)
    ).one()


def _states(company_id) -> dict[str, object]:
    data = client_orders.read("studio")
    found = {}
    for order in data["orders"]:
        enquiry = _by_text(company_id, order["text"])
        detail = db.session.scalar(select(OrderDetail).where(OrderDetail.enquiry_id == enquiry.id))
        quote = db.session.scalar(select(Quote).where(Quote.enquiry_id == enquiry.id))
        found[order["key"]] = (enquiry, detail, quote)
    return found


def test_the_studio_has_an_order_at_every_point(app, ctx, owner_id):
    company = make_orders_sample(owner_id, "studio")
    assert company.is_sample and BEING_MADE not in company.settings
    states = _states(company.id)

    _, detail, quote = states["new"]
    assert detail is None and quote is None

    _, detail, quote = states["asked"]
    assert detail.state == "waiting_for_client" and set(detail.questions) == {
        "material",
        "deadline",
    }
    assert quote is None

    _, detail, quote = states["quoted"]
    assert detail.state == "complete" and quote is not None and quote.status == "sent"

    _, _, quote = states["accepted"]
    assert quote.status == "accepted"
    assert db.session.scalar(select(JobBrief).where(JobBrief.quote_id == quote.id))
    steps = pieces.pieces_of(company.id, quote.id)
    assert steps and all(each.person_id for each in steps)

    _, _, quote = states["handed_in"]
    handed = pieces.pieces_of(company.id, quote.id)[0]
    assert db.session.get(Task, handed.task_id).status == "handed_in"

    def delivery(key):
        return db.session.scalars(
            select(Delivery).where(Delivery.quote_id == states[key][2].id).order_by(Delivery.round)
        ).all()

    assert [each.state for each in delivery("delivered")] == ["sent"]
    assert [each.state for each in delivery("ok")] == ["ok"]
    assert delivery("changes")[0].state == "changes"
    assert any(
        "round" in each.title.casefold()
        for each in pieces.pieces_of(company.id, states["changes"][2].id)
    )
    # Code sent the client's words to the Delivery manager (the work waits for an answer), and
    # a complaint is the owner's
    assert [(each.sorted_as, each.state) for each in delivery("complaint")][0][0] == "complaint"

    # Nothing is left for a worker: the tick would send it to a real model
    left = db.session.scalars(
        select(Task).where(Task.company_id == company.id, Task.status.in_(client_orders.RUNNABLE))
    ).all()
    assert left == []


def test_made_twice_without_errors(app, ctx, owner_id):
    first = make_orders_sample(owner_id, "studio")
    second = make_orders_sample(owner_id, "studio")
    assert first.id != second.id
    assert (
        db.session.scalar(select(db.func.count()).select_from(Company).where(Company.is_sample))
        >= 2
    )


def test_an_unknown_sample_is_refused(app, ctx, owner_id):
    from app.core.errors import AppError

    with pytest.raises(AppError, match="studio"):
        client_orders.read("nothing_like_this")


def test_the_tick_leaves_a_company_being_made_alone(app, ctx, company_id):
    from datetime import UTC, datetime

    from app.core.history import emit_event
    from app.core.transaction import transaction
    from app.engine import dispatcher
    from app.models.history import Event

    company = db.session.get_one(Company, company_id)
    company.settings = company.settings | {BEING_MADE: True}
    with transaction():
        emit_event(company_id, "test.something", {})
    now = datetime.now(UTC)
    dispatcher.dispatch_events(now)
    waiting = select(Event).where(Event.company_id == company_id, Event.dispatched_at.is_(None))
    assert db.session.scalars(waiting).all()
    # The command that makes it handles its own events
    dispatcher.dispatch_events(now, company_id=company_id)
    assert not db.session.scalars(waiting.execution_options(populate_existing=True)).all()


def test_tasks_sent_inside_are_kept_not_queued(app, ctx, company_id, sent_jobs):
    import uuid

    from app.core import jobs
    from app.core.transaction import transaction

    task_id = uuid.uuid4()
    with jobs.kept_here() as kept, transaction():
        jobs.send_task_after_commit(task_id)
    assert kept == [task_id] and sent_jobs == []
