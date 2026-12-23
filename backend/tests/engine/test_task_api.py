"""S3-17: reading tasks, asking for work, trying again, and the employee's profile."""

import threading
import uuid
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select, update

from app.core.history import Actor
from app.core.task_kinds import NeedsHelp, TryAgainLater
from app.engine.execution import execute_task
from app.engine.gateway.adapters.fake import FakeAdapter, fill
from app.extensions import db
from app.models.org import Member
from app.models.work import Task
from app.packs.inventory.report import STOCK_REPORT
from app.services.work.tasks import ask_for_work, create_task
from conftest import csrf_headers, login, make_company, make_staff
from crew import KIND, runs_of
from shop import build_shop

COMPANY = "/api/v1/companies/{}"


class Api:
    """One logged-in browser and the company it looks at.

    The app context is closed around every request: an open one would share the login.
    """

    def __init__(self, app, client, company_id, ceo_id, member_id) -> None:
        self.app, self.client = app, client
        self.company_id, self.member_id = company_id, member_id
        # Whom the owner asks; the Inventory Manager gets the work from there
        self.ceo_id = ceo_id

    def get(self, path, status=200):
        response = self.client.get(COMPANY.format(self.company_id) + path)
        assert response.status_code == status, response.get_json()
        return response.get_json()

    def post(self, path, body=None, status=200):
        response = self.client.post(
            COMPANY.format(self.company_id) + path, json=body, headers=csrf_headers(self.client)
        )
        assert response.status_code == status, response.get_json()
        return response.get_json()

    def ask(self, status=201, **changes):
        body = {"member_id": str(self.ceo_id), "type": STOCK_REPORT} | changes
        return self.post("/tasks", body, status)

    def work(self, task):
        with self.app.app_context():
            outcome = execute_task(uuid.UUID(task["id"]))
            db.session.remove()
        return outcome


@pytest.fixture
def api(app, owner_client, owner_id) -> Api:
    company_id = make_company(app, owner_id)
    with app.app_context():
        shop = build_shop(company_id)
        shop.stock(shop.wax, "20")
        ids = dict(db.session.execute(select(Member.role_key, Member.id)).all())
        db.session.remove()
    return Api(app, owner_client, company_id, ids["ceo"], ids["inventory_manager"])


# --- Asking and reading ---------------------------------------------------------------------


def test_the_owner_asks_for_a_report_and_reads_it(api, sent_jobs):
    asked = api.ask()

    assert (asked["title"], asked["status"], asked["because"]) == ("Stock report", "ready", None)
    assert sent_jobs == [(uuid.UUID(asked["id"]), "interactive")]
    assert api.work(asked) == "done"
    task = api.get(f"/tasks/{asked['id']}")
    assert task["status"] == "done"
    assert task["headline"] == task["result"]["headline"]
    assert [row["name"] for row in task["result"]["can_make"]] == ["Rose candle"]
    [run] = task["runs"]
    assert [(step["kind"], step["label"]) for step in run["steps"]] == [
        ("code", "Calculated the stock and what can still be made"),
        ("model", "Asked the AI model"),
        ("tool", "Looked up what has to be reordered"),
        ("tool", "Looked up what can still be made"),
        ("model", "Asked the AI model"),
        ("code", "Compared the answer with the records"),
    ]
    assert run["cost_micros"] > 0


def test_mistakes_the_check_found_can_be_read(api, monkeypatch):
    def lie(request, route):
        return fill(request.output_schema) | {"headline": "Something lasts 99 days."}

    monkeypatch.setattr(FakeAdapter, "script", staticmethod(lie))
    asked = api.ask()
    api.work(asked)

    task = api.get(f"/tasks/{asked['id']}")

    assert task["result"]["words_by"] == "code"
    problems = [step["problems"] for step in task["runs"][0]["steps"] if step["problems"]]
    assert problems == [["headline: the number '99 days' is not right here."]] * 2


def test_asking_twice_gives_the_same_task_until_it_is_done(api, sent_jobs):
    first = api.ask()
    again = api.ask(status=200)

    assert again["id"] == first["id"]
    assert len(sent_jobs) == 1
    api.work(first)
    assert api.ask()["id"] != first["id"]


def test_two_clicks_at_the_same_moment_create_one_task(app, crew):
    member_id = crew.hire().id
    company_id, results = crew.company_id, []
    together = threading.Barrier(2)

    def click():
        with app.app_context():
            together.wait()
            task, is_new = ask_for_work(company_id, member_id, KIND, actor=Actor.system())
            results.append((task.id, is_new))
            db.session.remove()

    clicks = [threading.Thread(target=click) for _ in range(2)]
    for each in clicks:
        each.start()
    for each in clicks:
        each.join()

    assert len({task_id for task_id, _ in results}) == 1
    assert sorted(is_new for _, is_new in results) == [False, True]


def test_asking_again_restarts_a_task_that_needed_help(crew):
    member = crew.hire()
    crew.work = _raise(NeedsHelp("The stock has no units."))
    task_id = crew.task(member)
    execute_task(task_id)

    task, is_new = ask_for_work(crew.company_id, member.id, KIND, actor=Actor.system())

    assert (task.id, task.status, is_new) == (task_id, "ready", False)


def test_work_outside_the_job_is_refused_and_not_stored(api):
    error = api.ask(status=409, type="inv.place_order")["error"]
    assert error["code"] == "cannot_run"
    assert error["message"] == "Aditi has nobody who can do this kind of work yet."
    assert api.get("/tasks")["tasks"] == []


def test_ids_of_another_company_are_not_found(app, api, owner_id):
    """The same owner, so only the query keeps the two apart."""
    task = api.ask()
    other = Api(
        app, api.client, make_company(app, owner_id, name="Second"), api.ceo_id, api.member_id
    )

    assert other.get(f"/tasks/{task['id']}", 404)["error"]["code"] == "task_not_found"
    assert other.post(f"/tasks/{task['id']}/retry", status=404)["error"]["code"] == "task_not_found"
    assert other.get(f"/members/{api.member_id}", 404)["error"]["code"] == "member_not_found"
    assert other.ask(status=404)["error"]["code"] == "member_not_found"
    assert other.get("/tasks")["tasks"] == []
    assert other.get(f"/tasks?member_id={api.member_id}")["tasks"] == []


def test_staff_read_but_do_not_ask(app, api, staff_sees_all):
    task = api.ask()
    api.work(task)
    make_staff(app, api.company_id)
    client = app.test_client()
    login(client, "staff@example.com")
    staff = Api(app, client, api.company_id, api.ceo_id, api.member_id)

    assert staff.ask(status=403)["error"]["message"] == "Only the company owner can do this."
    staff.post(f"/tasks/{task['id']}/retry", status=403)
    seen = staff.get(f"/tasks/{task['id']}")
    assert seen["headline"]
    assert seen["runs"][0]["cost_micros"] is None
    assert staff.get(f"/members/{api.member_id}")["can_work"] is True


# --- Trying again ---------------------------------------------------------------------------


def test_only_a_task_that_waits_for_help_can_be_tried_again(api, sent_jobs):
    task = api.ask()
    error = api.post(f"/tasks/{task['id']}/retry", status=409)["error"]
    assert error["code"] == "task_not_waiting"

    with api.app.app_context():
        db.session.execute(update(Task).values(status="needs_help", status_reason="It is stuck."))
        db.session.commit()
        db.session.remove()
    [waiting] = api.get("/tasks?view=needs_you")["tasks"]
    assert waiting["status_reason"] == "It is stuck."

    again = api.post(f"/tasks/{task['id']}/retry")

    assert (again["status"], again["status_reason"]) == ("ready", None)
    assert len(sent_jobs) == 2
    assert api.get("/tasks?view=needs_you")["tasks"] == []


# --- The lists ------------------------------------------------------------------------------


def test_today_holds_what_goes_on_and_what_changed_today(api):
    long_ago = datetime.now(UTC) - timedelta(days=3)
    cases = {
        "running since long": ("running", long_ago),
        "waiting since long": ("retry_scheduled", long_ago),
        "done today": ("done", datetime.now(UTC)),
        "done long ago": ("done", long_ago),
        "stuck long ago": ("needs_help", long_ago),
    }
    with api.app.app_context():
        for title, (status, changed) in cases.items():
            db.session.add(
                Task(
                    company_id=api.company_id,
                    type="check",
                    title=title,
                    status=status,
                    created_by_kind="system",
                    created_at=long_ago,
                    updated_at=changed,
                    data_origin="generated",
                )
            )
        db.session.commit()
        db.session.remove()

    def titles(path):
        return {task["title"] for task in api.get(path)["tasks"]}

    assert titles("/tasks?view=today") == {"running since long", "waiting since long", "done today"}
    assert titles("/tasks?view=needs_you") == {"stuck long ago"}
    assert titles("/tasks") == set(cases)


def test_the_tasks_of_one_employee_newest_first(api):
    ids = []
    for _ in range(3):
        task = api.ask()
        api.work(task)
        ids.insert(0, task["id"])
    path = f"/tasks?member_id={api.member_id}&limit=2"

    first = api.get(path)
    rest = api.get(f"{path}&cursor={first['next_cursor']}")

    assert [task["id"] for task in first["tasks"] + rest["tasks"]] == ids
    assert rest["next_cursor"] is None
    assert api.get(f"/tasks?member_id={uuid.uuid4()}")["tasks"] == []


def test_every_attempt_is_kept_newest_first(app, api):
    """A task that failed once and then worked."""
    task = api.ask()
    real = FakeAdapter.script
    try:
        FakeAdapter.script = staticmethod(_raise(TryAgainLater("Busy.")))
        api.work(task)
    finally:
        FakeAdapter.script = real
    waiting = api.get(f"/tasks/{task['id']}")
    assert (waiting["status"], waiting["status_reason"]) == ("retry_scheduled", "Busy.")
    assert waiting["next_attempt_at"] is not None
    with app.app_context():
        db.session.execute(update(Task).values(status="ready"))
        db.session.commit()
        db.session.remove()
    api.work(task)

    runs = api.get(f"/tasks/{task['id']}")["runs"]

    assert [(run["attempt"], run["status"]) for run in runs] == [(2, "done"), (1, "failed")]
    with app.app_context():
        assert runs_of(uuid.UUID(task["id"])) == [(1, "failed"), (2, "done")]
        db.session.remove()


def _raise(error):
    def work(*_):
        raise error

    return work


# --- The profile ----------------------------------------------------------------------------


def test_the_profile_says_what_the_employee_does_and_when(api):
    profile = api.get(f"/members/{api.member_id}")

    assert profile["can_work"] is True
    assert profile["mission"].startswith("Make sure the business never runs out")
    assert "Placing orders or talking to suppliers." in profile["out_of_scope"]
    assert profile["may_use"][0] == "See the stock of every item and what is on order"
    assert profile["work"] == [{"key": STOCK_REPORT, "title": "Stock report"}]
    [weekly] = profile["works_when"]
    assert weekly["label"] == "Every Monday at 8:00"
    assert datetime.fromisoformat(weekly["next_run_at"]).weekday() == 0


def test_the_ceos_profile_says_what_starts_its_work(api):
    found = api.get(f"/members/{api.ceo_id}")["works_when"]
    brief, event = (each for each in found if each["label"] != "Every Monday at 10:00")
    # The weekly look, which the CEO leads (S45-02)
    assert len(found) == 3

    assert brief["label"] == "Every day at 8:00"
    assert event["label"].startswith("When a material drops to its reorder level")
    assert event["next_run_at"] is None


def test_an_employee_without_a_job_description_cannot_work_yet(api):
    with api.app.app_context():
        nobody = db.session.scalar(select(Member.id).where(Member.role_key == "sales_manager"))
        db.session.remove()

    profile = api.get(f"/members/{nobody}")

    assert (profile["can_work"], profile["mission"], profile["work"]) == (False, None, [])


def test_a_task_for_a_person_is_theirs_to_do(crew):
    person = crew.member("ceo")
    person.kind = "human"
    db.session.commit()

    task, _ = create_task(
        crew.company_id, type=KIND, title="Sign", member=person, actor=Actor.system()
    )

    assert task.status_reason == f"This is for {person.display_name} to do."
