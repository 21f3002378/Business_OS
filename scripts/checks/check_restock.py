"""CI: the hero flow through a real worker. One request comes; approving it twice orders once.

Runs inside the production image, next to its worker, with the stand-in model:
docker exec --interactive web python - COMPANY_ID < scripts/checks/check_restock.py
"""

import sys
import time
import uuid
from concurrent.futures import ThreadPoolExecutor

from sqlalchemy import func, select

from app.core.errors import AppError
from app.core.history import Actor
from app.extensions import db
from app.models.control import Approval
from app.models.ledger import LedgerEntry
from app.models.org import Member
from app.models.work import Task
from app.packs.inventory.models import PurchaseOrder
from app.services.work.approvals import decide
from app.services.work.asking import ask
from wsgi import app

OWNER = Actor(kind="user", id="ci")


def bought(company_id: uuid.UUID) -> tuple[int, int]:
    """How many purchase orders there are, and all the money ever promised to suppliers."""
    db.session.rollback()
    orders = select(func.count()).where(PurchaseOrder.company_id == company_id)
    promised = select(func.coalesce(func.sum(LedgerEntry.amount_minor), 0)).where(
        LedgerEntry.company_id == company_id, LedgerEntry.kind == "commitment"
    )
    return db.session.scalar(orders), int(db.session.scalar(promised))


def approve(company_id: uuid.UUID, approval_id: uuid.UUID) -> str:
    with app.app_context():
        return decide(company_id, approval_id, "approve", actor=OWNER).status


def main(company_id: uuid.UUID) -> None:
    roles = dict(
        db.session.execute(
            select(Member.role_key, Member.id).where(Member.company_id == company_id)
        ).all()
    )
    try:
        ask(company_id, roles["procurement_manager"], "inv.restock_plan", actor=OWNER)
    except AppError as error:
        assert error.code == "ask_the_contact", error.code
    else:
        raise AssertionError("an employee below the CEO took work from the owner")

    before = bought(company_id)
    task, _ = ask(company_id, roles["ceo"], "inv.restock", actor=OWNER)
    task_id = task.id
    for _ in range(90):
        db.session.rollback()
        task = db.session.get_one(Task, task_id, populate_existing=True)
        if task.status not in ("ready", "running", "waiting_children"):
            break
        time.sleep(1)
    assert task.status == "waiting_approval", (task.status, task.status_reason)
    [request] = db.session.scalars(select(Approval).where(Approval.task_id == task_id)).all()
    approval_id, amount = request.id, request.amount_minor
    suppliers = len(request.action["arguments"]["orders"])
    assert request.card["words_by"] == "model" and amount > 0 and suppliers > 0
    assert bought(company_id) == before, "something was ordered before the owner said yes"

    # Twice at the same moment, and once more later
    with ThreadPoolExecutor(2) as pool:
        answers = list(pool.map(lambda _: approve(company_id, approval_id), range(2)))
    answers.append(approve(company_id, approval_id))
    assert answers == ["approved"] * 3, answers
    after = bought(company_id)
    assert after == (before[0] + suppliers, before[1] + amount), (before, after, amount)
    print(f"One request, approved {len(answers)} times: {suppliers} orders, once each.")


with app.app_context():
    main(uuid.UUID(sys.argv[1]))
