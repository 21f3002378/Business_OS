"""CI: hiring through a real worker. Approving twice hires one employee, who then starts work.

Runs inside the production image, next to its worker, with the stand-in model:
docker exec --interactive web python - COMPANY_ID < scripts/checks/check_hiring.py
"""

import sys
import time
import uuid
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor

from sqlalchemy import select

from app.core.history import Actor
from app.extensions import db
from app.models.control import Approval
from app.models.org import Member
from app.models.work import Task
from app.services.work.approvals import decide
from app.services.company.hiring import ask_to_hire
from wsgi import app

OWNER = Actor(kind="user", id="ci")
WISH = "I need someone who reminds customers to pay"
MOVING = ("ready", "running", "retry_scheduled")


def team(company_id: uuid.UUID) -> dict[uuid.UUID, str]:
    db.session.rollback()
    rows = select(Member.id, Member.status).where(Member.company_id == company_id)
    return {row.id: row.status for row in db.session.execute(rows)}


def wait_for(which: Callable[[], list[Task]]) -> list[Task]:
    """The worker has a minute and a half to finish these tasks, or to ask the owner."""
    for _ in range(90):
        db.session.rollback()
        db.session.expire_all()
        tasks = which()
        if tasks and all(task.status not in MOVING for task in tasks):
            return tasks
        time.sleep(1)
    raise AssertionError([(task.type, task.status, task.status_reason) for task in which()])


def approve_again_and_again(company_id: uuid.UUID, task: Task) -> None:
    """Twice at the same moment, and once more later."""
    query = select(Approval.id).where(Approval.task_id == task.id, Approval.status == "pending")
    [approval_id] = db.session.scalars(query).all()

    def approve(_: int) -> str:
        with app.app_context():
            return decide(company_id, approval_id, "approve", actor=OWNER).status

    with ThreadPoolExecutor(2) as pool:
        answers = list(pool.map(approve, range(2)))
    answers.append(approve(2))
    assert answers == ["approved"] * 3, answers


def main(company_id: uuid.UUID) -> None:
    before = team(company_id)
    asked, _ = ask_to_hire(company_id, WISH, actor=OWNER)
    asked_id = asked.id
    [asked] = wait_for(lambda: [db.session.get_one(Task, asked_id)])
    assert asked.status == "waiting_approval", (asked.status, asked.status_reason)
    assert team(company_id) == before, "somebody was hired before the owner said yes"

    approve_again_and_again(company_id, asked)
    after = team(company_id)
    [new] = after.keys() - before.keys()
    assert after[new] == "probation", after[new]

    work = wait_for(
        lambda: list(db.session.scalars(select(Task).where(Task.assignee_id == new)).all())
    )
    ended = sorted(task.status for task in work)
    assert set(ended) <= {"done", "waiting_approval"}, ended
    waiting = [task for task in work if task.status == "waiting_approval"]
    # On probation the change is asked for, and approving it twice notes it once
    [reminders] = waiting
    approve_again_and_again(company_id, reminders)
    assert team(company_id) == after
    print(f"Hired once, although approved 3 times. First work: {', '.join(ended)}.")


with app.app_context():
    main(uuid.UUID(sys.argv[1]))
