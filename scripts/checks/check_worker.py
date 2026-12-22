"""CI: a real worker runs a real task, and a job delivered many times runs once.

Runs inside the production image, next to its worker, with the stand-in model:
docker exec --interactive web python - COMPANY_ID < scripts/checks/check_worker.py
"""

import sys
import time
import uuid

from sqlalchemy import select

from app.core.history import Actor
from app.extensions import db
from app.models.org import Member
from app.models.work import Run, RunStep, Task
from app.services.work.tasks import ask_for_work
from wsgi import app, celery_app

COPIES = 5


def deliver(task_id: uuid.UUID) -> None:
    celery_app.send_task("businessos.execute_task", args=[str(task_id)], queue="background")


def queues_are_empty() -> bool:
    with celery_app.connection_or_acquire() as connection:
        client = connection.default_channel.client
        return not any(client.llen(queue) for queue in ("interactive", "background"))


def main(company_id: uuid.UUID) -> None:
    query = select(Member).where(
        Member.company_id == company_id, Member.role_key == "inventory_manager"
    )
    member = db.session.scalars(query).one()
    task, is_new = ask_for_work(
        company_id, member.id, "inv.stock_report", actor=Actor(kind="user", id="ci")
    )
    assert is_new
    task_id = task.id
    # Asking has already sent the job once; two processes now get copies at the same moment
    for _ in range(COPIES):
        deliver(task_id)

    for _ in range(60):
        db.session.rollback()
        task = db.session.get_one(Task, task_id, populate_existing=True)
        if task.status not in ("ready", "running"):
            break
        time.sleep(1)
    assert task.status == "done", (task.status, task.status_reason)
    finished_at = task.updated_at

    # And once more after it is done
    deliver(task_id)
    for _ in range(30):
        if queues_are_empty():
            break
        time.sleep(1)
    time.sleep(3)

    db.session.rollback()
    task = db.session.get_one(Task, task_id, populate_existing=True)
    runs = db.session.scalars(select(Run).where(Run.task_id == task_id)).all()
    assert [(run.attempt, run.status) for run in runs] == [(1, "done")], runs
    assert (task.attempts, task.updated_at) == (1, finished_at)
    steps = db.session.scalars(select(RunStep).where(RunStep.run_id == runs[0].id)).all()
    providers = {step.provider for step in steps if step.kind == "model"}
    assert providers == {"fake"}, providers
    assert task.result["words_by"] == "model"
    assert task.result["to_reorder"] and task.result["can_make"]
    print(f"One report from {COPIES + 2} deliveries of one job: {len(steps)} steps, 1 run.")


with app.app_context():
    main(uuid.UUID(sys.argv[1]))
