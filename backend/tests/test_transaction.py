"""S2-04: services combine into one transaction; the outermost one commits."""

import pytest
from sqlalchemy import func, select

from app.core.history import Actor
from app.core.transaction import transaction
from app.extensions import db
from app.models import AuditEntry, Contact, Event
from app.services.records.contacts import create_contact

ACTOR = Actor.system()


def count(model) -> int:
    return db.session.scalar(select(func.count()).select_from(model))


def saved_contacts() -> int:
    """Counted from another connection, so only committed rows are seen."""
    with db.engine.connect() as connection:
        return connection.scalar(select(func.count()).select_from(Contact))


def add(company_id, name="Asha"):
    return create_contact(company_id, kind="customer", name=name, actor=ACTOR)


def test_a_service_called_alone_commits(company_id):
    add(company_id)

    assert saved_contacts() == 1


def test_only_the_outermost_transaction_commits(company_id):
    with transaction():
        add(company_id, "Asha")
        assert saved_contacts() == 0
        add(company_id, "Bina")

    assert saved_contacts() == 2


def test_a_failure_undoes_every_step_with_its_history(company_id):
    audits, events = count(AuditEntry), count(Event)

    with pytest.raises(ZeroDivisionError), transaction():
        add(company_id)
        _ = 1 / 0

    assert (count(Contact), count(AuditEntry), count(Event)) == (0, audits, events)


def test_a_swallowed_inner_failure_still_saves_nothing(company_id):
    with pytest.raises(RuntimeError, match="nothing was saved"), transaction():
        add(company_id)
        try:
            with transaction():
                raise ValueError("inner step")
        except ValueError:
            pass

    assert saved_contacts() == 0


def test_the_next_transaction_works_after_a_failure(company_id):
    with pytest.raises(ValueError, match="stop"), transaction():
        raise ValueError("stop")

    add(company_id)

    assert saved_contacts() == 1
