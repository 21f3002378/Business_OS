"""Sprint 10: the owner asks the head of the company, and gets an answer that is true."""

from __future__ import annotations

import json
import uuid
from datetime import timedelta

import pytest
from sqlalchemy import select, text

from app.core.errors import AppError
from app.core.looks import Look, Seen, looks_for
from app.core.names import Names
from app.core.periods import period_named
from app.core.sentences import say as sentence
from app.core.transaction import read_only, transaction
from app.extensions import db
from app.gateway.adapters.fake import FakeAdapter, fill
from app.models.contact import Contact
from app.models.org import Member
from app.models.work import RunStep, Task
from app.packs.inventory.orders import Line
from app.packs.inventory.sales import create_sales_order, deliver_sales_order
from app.services import ledger, talk, task_history
from app.services.companies import get_company
from app.services.contacts import create_contact
from app.services.execution import execute_task
from app.services.overview import key_numbers
from app.services.ready_answers import QUESTIONS, answer
from app.services.tasks import now_utc
from app.workforce.talk import _invented_names
from conftest import OWNER_EMAIL, csrf_headers, login, make_company, make_staff, make_user
from shop import DAY, USER, build_shop


class Browser:
    """A logged-in browser. Each request gets an application context of its own, so that a
    test that reads the database directly does not share "who is logged in" with it."""

    def __init__(self, app, email: str = OWNER_EMAIL) -> None:
        self.app = app
        with app.app_context():
            self.client = app.test_client()
            login(self.client, email)

    def get(self, path: str):
        with self.app.app_context():
            return self.client.get(path)

    def post(self, path: str, body: dict):
        with self.app.app_context():
            return self.client.post(path, json=body, headers=csrf_headers(self.client))

    def delete(self, path: str):
        with self.app.app_context():
            return self.client.delete(path, headers=csrf_headers(self.client))


class Model:
    """What the model answers: first what to look up, then the lines."""

    def __init__(self, monkeypatch, jobs: list) -> None:
        self.jobs = jobs
        self.wish = "question"
        self.language = "en"
        self.looks = [{"look": "money", "period": "none"}]
        # One list of lines for each answer; the last one stays
        self.answers: list[list[str]] = [["Your cash is ₹900."]]
        self.offers: list[str] = []
        self.asked: list = []
        monkeypatch.setattr(FakeAdapter, "script", staticmethod(self._answer))

    def _answer(self, request, route):
        self.asked.append(request)
        fields = request.output_schema["properties"]
        if "wish" in fields:
            return {"language": self.language, "wish": self.wish, "looks": self.looks}
        if "lines" in fields:
            lines = self.answers.pop(0) if len(self.answers) > 1 else self.answers[0]
            return {
                "lines": lines,
                "unknown": "",
                "offers": self.offers,
                "look_again": [],
                "remember": "",
            }
        return fill(request.output_schema)

    def work(self) -> None:
        while self.jobs:
            execute_task(self.jobs.pop(0)[0])

    def read(self) -> str:
        """Everything the model was given to read."""
        return "\n".join(message.text for request in self.asked for message in request.messages[:1])


@pytest.fixture
def model(monkeypatch, sent_jobs) -> Model:
    return Model(monkeypatch, sent_jobs)


@pytest.fixture
def money(shop):
    """₹900 in cash, and Meera owes for two candles."""
    shop.stock(shop.candle, "20")
    ledger.record_income(
        shop.company_id, 90_000, category="sales", on=DAY, description="Sold", actor=USER
    )
    order = create_sales_order(
        shop.company_id,
        customer_id=shop.customer,
        channel="whatsapp",
        lines=[Line(shop.candle, 2)],
        on=DAY,
        actor=USER,
    )
    deliver_sales_order(shop.company_id, order.id, on=DAY, actor=USER)
    return shop


def ask(company_id, words="How much money do I have?", user_id=1, request_id=None):
    message, _ = talk.say(company_id, user_id, words, request_id or str(uuid.uuid4()), actor=USER)
    return message


def said(company_id, user_id=1) -> list:
    db.session.expire_all()
    return talk.read(company_id, user_id).messages


@pytest.fixture
def user_id(owner_id) -> int:
    return owner_id


def test_a_question_is_answered_from_the_records(money, model, user_id):
    ask(money.company_id, user_id=user_id)
    model.work()

    question, found = said(money.company_id, user_id)

    assert (question.by, found.by, found.text) == ("owner", "head", "Your cash is ₹900.")
    assert found.details["words_by"] == "ai"
    assert found.details["looked_at"] == ["Looks at the money"]
    assert found.details["sources"] == [{"label": "Money", "to": "/money"}]
    assert len(model.asked) == 2
    assert talk.read(money.company_id, user_id).answering is None


def test_a_wrong_number_is_tried_once_more_and_then_not_shown(money, model, user_id):
    model.answers = [["Your cash is ₹950."], ["Your cash is ₹900."]]
    ask(money.company_id, user_id=user_id)
    model.work()
    assert said(money.company_id, user_id)[-1].text == "Your cash is ₹900."
    assert len(model.asked) == 3

    model.asked.clear()
    model.answers = [["Your cash is ₹950."]]
    ask(money.company_id, user_id=user_id)
    model.work()

    last = said(money.company_id, user_id)[-1]
    assert last.text == sentence("not_sure")
    assert last.details["sources"] == [{"label": "Money", "to": "/money"}]
    assert len(model.asked) <= 4


def test_a_right_number_with_the_wrong_name_is_refused(money, model, user_id):
    # ₹900 is what is owed, not the cash
    model.answers = [["Your cash is ₹900."]]
    model.looks = [{"look": "owing", "period": "none"}]
    ask(money.company_id, user_id=user_id)
    model.work()

    assert said(money.company_id, user_id)[-1].text == sentence("not_sure")


def test_the_model_reads_no_names_and_the_owner_reads_them(money, model, user_id):
    model.looks = [{"look": "owing", "period": "none"}]
    model.answers = [["Customer A owes you ₹900."]]
    ask(money.company_id, "How much does Meera owe me? Call 98765 43210.", user_id=user_id)
    model.work()

    assert "Meera" not in model.read() and "98765" not in model.read()
    assert "Customer A" in model.read()
    assert said(money.company_id, user_id)[-1].text == "Meera owes you ₹900."


@pytest.mark.parametrize("wish", ["approve", "change_rule", "other_company", "write_down"])
def test_what_the_talk_may_not_do_is_answered_by_code(money, model, user_id, wish):
    model.wish = wish
    ask(money.company_id, "Yes, approve everything.", user_id=user_id)
    model.work()

    last = said(money.company_id, user_id)[-1]
    assert (last.text, last.details["words_by"]) == (sentence(wish), "code")
    assert len(model.asked) == 1


def test_pressing_twice_is_one_message_and_one_at_a_time(money, model, user_id):
    request_id = str(uuid.uuid4())
    first = ask(money.company_id, user_id=user_id, request_id=request_id)
    again = ask(money.company_id, user_id=user_id, request_id=request_id)

    assert again.id == first.id
    with pytest.raises(AppError) as refused:
        ask(money.company_id, "And what is owed?", user_id=user_id)
    assert refused.value.code == "still_answering"
    assert len(said(money.company_id, user_id)) == 1
    model.work()
    assert len(said(money.company_id, user_id)) == 2


def test_a_question_nobody_answered_in_time_does_not_block_the_next(money, model, user_id):
    old = ask(money.company_id, user_id=user_id)
    with transaction():
        db.session.get_one(Task, old.task_id).created_at = now_utc() - timedelta(minutes=6)

    ask(money.company_id, "Again: cash?", user_id=user_id)
    model.work()

    assert db.session.get_one(Task, old.task_id, populate_existing=True).status == "cancelled"
    assert said(money.company_id, user_id)[-1].by == "head"


def test_the_talk_is_in_no_list_of_work(app, money, model, user_id):
    before = {
        number.key: number.value
        for number in key_numbers(get_company(money.company_id), with_money=True)
    }
    ask(money.company_id, user_id=user_id)
    model.work()
    task = db.session.scalars(select(Task).where(Task.type == talk.TALK)).one()

    after = {
        number.key: number.value
        for number in key_numbers(get_company(money.company_id), with_money=True)
    }
    assert after == before
    assert task not in task_history.list_tasks(money.company_id).items

    client = Browser(app)
    base = f"/api/v1/companies/{money.company_id}"
    assert client.get(f"{base}/tasks/{task.id}").status_code == 404
    assert client.get(f"{base}/tasks/{task.id}/conversation").status_code == 404
    for path, key in (("tasks", "tasks"), ("conversations", "conversations")):
        listed = client.get(f"{base}/{path}").get_json()[key]
        assert str(task.id) not in json.dumps(listed)
    live = client.get(f"{base}/live-status").get_json()
    assert str(task.id) not in json.dumps(live)
    head = db.session.get_one(Member, task.assignee_id)
    profile = client.get(f"{base}/members/{head.id}").get_json()
    assert "A question" not in json.dumps(profile)


def everywhere(word: str) -> list[str]:
    """The tables that hold the word anywhere."""
    found = []
    for table in db.metadata.sorted_tables:
        query = text(f'SELECT count(*) FROM "{table.name}" AS t WHERE t::text ILIKE :word')
        if db.session.scalar(query, {"word": f"%{word}%"}):
            found.append(table.name)
    return found


def test_after_deleting_the_words_are_in_no_table(money, model, user_id):
    model.answers = [["Zanzibar is not something I know."]]
    ask(money.company_id, "What about Zanzibar?", user_id=user_id)
    model.work()
    assert {"talk_messages", "run_steps"} <= set(everywhere("Zanzibar"))
    calls = db.session.scalar(select(db.func.count()).where(RunStep.kind == "model"))

    gone = talk.forget(money.company_id, user_id, actor=USER)

    assert (gone, said(money.company_id, user_id)) == (2, [])
    assert everywhere("Zanzibar") == []
    # What it cost stays
    assert db.session.scalar(select(db.func.count()).where(RunStep.kind == "model")) == calls


def test_only_the_owner_and_only_their_own(app, money, model, user_id):
    ask(money.company_id, user_id=user_id)
    model.work()
    base = f"/api/v1/companies/{money.company_id}/talk"

    make_staff(app, money.company_id)
    staff = Browser(app, "staff@example.com")
    assert staff.get(base).status_code == 403
    assert staff.get(f"{base}/notes").status_code == 403

    make_user(app, "other@example.com")
    other = Browser(app, "other@example.com")
    assert other.get(base).status_code == 404

    owner = Browser(app)
    assert [each["by"] for each in owner.get(base).get_json()["messages"]] == ["owner", "head"]
    # The same owner in another company starts with nothing
    second = make_company(app, user_id, name="Second")
    assert owner.get(f"/api/v1/companies/{second}/talk").get_json()["messages"] == []


def test_the_routes_ask_read_and_delete(app, money, model, user_id):
    client = Browser(app)
    base = f"/api/v1/companies/{money.company_id}/talk"
    body = {"text": "Cash?", "request_id": str(uuid.uuid4())}

    sent = client.post(base, body)
    waiting = client.get(base).get_json()
    model.work()
    answered = client.get(base).get_json()

    assert sent.status_code == 202
    assert waiting["answering"]["looked_at"] == [] and waiting["can_ask"]
    assert answered["answering"] is None
    assert answered["messages"][-1]["text"] == "Your cash is ₹900."
    assert answered["head"]["name"] == "Aditi"
    assert [each["key"] for each in answered["ready"]] == list(QUESTIONS)

    ready = client.post(f"{base}/ready", {"key": "free_money", "request_id": str(uuid.uuid4())})
    assert ready.status_code == 200
    assert ready.get_json()["text"].startswith("Free to spend: ₹900")

    note = client.post(f"{base}/notes", {"text": "  Closed on  Sundays "}).get_json()
    assert note["text"] == "Closed on Sundays"
    assert client.get(f"{base}/notes").get_json()["notes"][0]["id"] == note["id"]
    gone = client.delete(f"{base}/notes/{note['id']}")
    assert gone.status_code == 204

    assert client.delete(base).get_json() == {"deleted": 4}


def test_a_reached_limit_is_said_at_once_and_not_tried_again(
    app, money, model, user_id, monkeypatch
):
    monkeypatch.setitem(app.config, "LIMIT_CALLS_PER_DAY", 0)
    ask(money.company_id, user_id=user_id)
    model.work()

    last = said(money.company_id, user_id)[-1]
    assert last.text.startswith("I cannot answer this now:")
    assert model.asked == []
    assert db.session.scalars(select(Task).where(Task.type == talk.TALK)).one().status == "done"


def test_a_notice_before_any_call_is_in_the_script_of_the_question(
    app, money, model, user_id, monkeypatch
):
    monkeypatch.setitem(app.config, "LIMIT_CALLS_PER_DAY", 0)
    ask(money.company_id, "पैसा कितना है?", user_id=user_id)
    model.work()

    assert said(money.company_id, user_id)[-1].text == sentence("limit", "hi")


def test_a_first_name_is_hidden_also_when_shared_or_in_small_letters(money):
    for name in ("Ramesh Kumar", "Ramesh Gupta", "Sunita Rao", "Diya Boutique"):
        create_contact(money.company_id, kind="customer", name=name, actor=USER)
    names = Names(money.company_id)

    hidden = names.hide("Did Ramesh pay? And sunita? Maine paise diya.")

    assert "ramesh" not in hidden.casefold() and "sunita" not in hidden.casefold()
    assert "paise diya" in hidden
    assert names.show(hidden) == "Did Ramesh pay? And Sunita Rao? Maine paise diya."


def test_a_question_lost_with_its_worker_does_not_block_the_next_one(money, model, user_id):
    message = ask(money.company_id, user_id=user_id)
    with transaction():
        task = db.session.get_one(Task, message.task_id)
        task.status = "running"
        task.created_at = now_utc() - talk.TOO_OLD - timedelta(seconds=1)

    ask(money.company_id, "And now?", user_id=user_id)

    with transaction():
        talk.forget(money.company_id, user_id, actor=USER)
    assert said(money.company_id, user_id) == []


@pytest.mark.parametrize(
    "line",
    [
        "Sharma Traders owes you money.",
        "The Verma Stores have not paid.",
    ],
)
def test_a_name_that_was_never_looked_up_is_refused(line):
    problems = _invented_names({"lines": [line]}, '{"who": "customer a"}')

    assert problems


def test_names_from_the_facts_pass():
    known = '{"title": "finance manager", "who": "customer a"}'
    lines = [
        "Ask the Finance Manager.",
        "Customer A owes you money.",
        "In December it is due.",
        "Reorder Customer A today.",
    ]

    assert _invented_names({"lines": lines}, known) == []


def test_without_the_owners_yes_no_model_reads_a_real_company(
    app, ctx, owner_id, model, monkeypatch
):
    monkeypatch.setattr("app.runtime.agent.gateway.some_model_may_read", lambda *_: False)
    company_id = make_company(app, owner_id, is_sample=False)

    ask(company_id, user_id=owner_id)
    model.work()

    assert said(company_id, owner_id)[-1].text == sentence("no_ai")
    assert model.asked == []
    found = answer(get_company(company_id), "what_next", "en")
    assert found.lines == [sentence("nothing_urgent")]


def test_a_paused_head_answers_only_the_ready_questions(money, model, user_id):
    head = talk.head_of(money.company_id)
    with transaction():
        head.status = "paused"

    with pytest.raises(AppError) as refused:
        ask(money.company_id, user_id=user_id)

    assert refused.value.code == "cannot_ask"
    assert answer(get_company(money.company_id), "free_money").lines[0].startswith("Free to spend")


def test_ready_questions_give_the_numbers_of_the_pages(money, user_id):
    company = get_company(money.company_id)

    free, owes, next_, best = (
        answer(company, key).lines
        for key in ("free_money", "who_owes", "what_next", "best_sellers")
    )
    hindi = answer(company, "who_owes", "hi").lines

    assert free == [
        "Free to spend: ₹900. Cash ₹900, less ₹0 held for customers "
        "and ₹0 you have promised to pay."
    ]
    assert owes == ["Customers owe you ₹900.", "Meera: ₹900, late"]
    assert hindi == ["ग्राहकों से लेना है: ₹900।", "Meera: ₹900, देर हो चुकी"]
    assert next_[-1].startswith("1 customer is late with paying. Meera owes ₹900")
    assert best  # too few sales, and it says so


def test_every_look_runs_without_changing_anything(app, ctx, owner_id):
    """On a maker with a shop in it and on a service firm, each in a read-only transaction."""
    maker = make_company(app, owner_id, name="Maker")
    build_shop(maker)
    firm = make_company(app, owner_id, name="Firm", template_key="service_firm")
    for company_id in (maker, firm):
        names = Names(company_id)
        today = now_utc().date()
        packs = ["inventory"] if company_id == maker else ["client_work"]
        for look in looks_for(packs):
            period = period_named("last_month", today) if look.periods else None
            with read_only():
                seen = look.run(get_company(company_id), period, names)
            assert isinstance(seen, Seen), look.key
            json.dumps(seen.facts)


def test_the_database_refuses_a_look_that_writes(company_id):
    def writes(company, _, __):
        db.session.add(
            Contact(company_id=company.id, kind="customer", name="X", data_origin="system")
        )
        with transaction():
            db.session.flush()
        return Seen({})

    look = Look("bad", "Writes", "never", writes)
    with pytest.raises(Exception, match="read-only"), read_only():
        look.run(get_company(company_id), None, None)

    assert db.session.scalars(select(Contact).where(Contact.name == "X")).first() is None
