"""S11-04: the owner tells Aditi what happened; she says it back; nothing is saved by the talk."""

from __future__ import annotations

import uuid

import pytest
from studio import set_day
from till import TODAY

from app.engine.execution import execute_task
from app.engine.gateway.adapters.fake import FakeAdapter, fill
from app.extensions import db
from app.models.written import WrittenDown
from app.services.records import ledger
from app.services.talk import talk
from shop import USER


class Model:
    def __init__(self, monkeypatch, jobs) -> None:
        self.jobs, self.asked = jobs, []
        self.language, self.wish = "en", "write_down"
        self.things: list[dict] = []
        monkeypatch.setattr(FakeAdapter, "script", staticmethod(self._answer))

    def _answer(self, request, route):
        self.asked.append(request)
        fields = request.output_schema["properties"]
        if "wish" in fields:
            return {"language": self.language, "wish": self.wish, "looks": []}
        if "things" in fields:
            return {"things": self.things}
        return fill(request.output_schema)

    def tell(self, company_id, user_id, words):
        talk.say(company_id, user_id, words, str(uuid.uuid4()), actor=USER)
        while self.jobs:
            execute_task(self.jobs.pop(0)[0])
        db.session.expire_all()
        return talk.read(company_id, user_id).messages[-1]


@pytest.fixture(autouse=True)
def today(monkeypatch):
    set_day(monkeypatch, TODAY)


@pytest.fixture
def model(monkeypatch, sent_jobs) -> Model:
    return Model(monkeypatch, sent_jobs)


def thing(kind, **more):
    return {
        "kind": kind, "amount": "", "what": "", "party": "", "day": "", "paid": "not_said",
        "items": [],
    } | more  # fmt: skip


def test_a_simple_sentence_is_read_by_code_and_needs_no_model(shop, model, owner_id):
    answer = model.tell(shop.company_id, owner_id, "Paid 2,000 for rent yesterday")
    card = answer.details["card"]
    assert [each["sentence"] for each in card["things"]] == ["You spent ₹2,000 on rent yesterday."]
    assert card["ready"] is True and card["words"] == "Paid 2,000 for rent yesterday"
    assert answer.text == "I understood this. Nothing is saved yet: look at it, then press Save."
    assert model.asked == []
    # Saying it saves nothing
    assert ledger.totals(shop.company_id).cash_minor == 0
    assert db.session.query(WrittenDown).count() == 0


def test_a_sentence_in_hindi_is_copied_by_the_model_and_read_by_code(shop, model, owner_id):
    model.language = "hi"
    model.things = [
        thing("came_in", amount="₹ 5 हज़ार", party="Customer A", day="कल", what="candles")
    ]
    answer = model.tell(shop.company_id, owner_id, "कल Meera से पांच हज़ार रुपये मिले")
    [each] = answer.details["card"]["things"]
    assert each["sentence"] == "₹5,000 came in from Meera for candles yesterday."
    assert len(model.asked) == 2
    # The model never saw the name
    assert "Meera" not in "\n".join(m.text for r in model.asked for m in r.messages[:1])


def test_the_model_only_copies_words_and_code_does_the_numbers(shop, model, owner_id):
    shop.stock(shop.candle, "20")
    model.things = [
        thing(
            "sold", party="Customer A", day="kal",
            items=[{"name": "Rose candle", "quantity": "do", "sum": "", "each": "₹450"}],
        )
    ]  # fmt: skip
    answer = model.tell(shop.company_id, owner_id, "kal Meera ko do rose candle becha 450 mein")
    [each] = answer.details["card"]["things"]
    assert each["sentence"].startswith("You sold 2 pcs Rose candle for ₹900 to Meera yesterday")


def test_two_things_in_one_sentence_make_two_cards_to_save_together(shop, model, owner_id):
    model.things = [
        thing("spent", amount="200", what="tea"),
        thing("came_in", amount="1000", party="Meera"),
    ]
    answer = model.tell(shop.company_id, owner_id, "tea 200 and Meera gave 1000")
    assert [each["kind"] for each in answer.details["card"]["things"]] == ["spent", "came_in"]


def test_what_is_not_something_to_write_is_told_so(shop, model, owner_id):
    model.things = []
    answer = model.tell(shop.company_id, owner_id, "Please write down my business")
    assert "Paid ₹2,000 for rent" in answer.text and "card" not in answer.details


def test_an_amount_that_cannot_be_read_is_a_problem_on_the_card(shop, model, owner_id):
    model.things = [thing("spent", amount="a lot", what="tea")]
    answer = model.tell(shop.company_id, owner_id, "spent a lot on tea")
    card = answer.details["card"]
    assert card["ready"] is False and "how much" in card["things"][0]["problems"][0]


def test_a_day_that_cannot_be_read_is_a_problem_and_a_future_day_too(shop, model, owner_id):
    model.things = [thing("spent", amount="100", day="someday")]
    card = model.tell(shop.company_id, owner_id, "spent 100 someday").details["card"]
    assert card["ready"] is False
    model.things = [thing("spent", amount="100", day="31 December")]
    card = model.tell(shop.company_id, owner_id, "spent 100 on 31 December").details["card"]
    # 31 December, said before it comes, means last year: more than 60 days ago
    assert card["ready"] is False and "60 days" in card["things"][0]["problems"][0]


def test_a_firm_without_stock_is_told_it_does_not_keep_that(studio, model, owner_id):
    answer = model.tell(studio.company_id, owner_id, "sold 3 candles for 300")
    assert "does not keep that" in answer.text


# --- A saved card stays saved (sprint 22, bug 5) -----------------------------------------------


def talk_of(app, company_id) -> dict:
    from talking import Browser

    return Browser(app).get(f"/api/v1/companies/{company_id}/talk").get_json()


def test_a_saved_card_stays_saved_when_the_talk_is_read_again(app, shop, model, owner_id):
    from talking import Browser

    answer = model.tell(shop.company_id, owner_id, "Paid 2,000 for rent yesterday")
    card = answer.details["card"]
    assert talk_of(app, shop.company_id)["messages"][-1]["card"]["saved"] == []

    thing_ = card["things"][0]
    body = {
        "group_id": card["group_id"],
        "sentence": card["words"],
        "things": [{"kind": thing_["kind"], "data": thing_["data"], "seen": thing_["sentence"]}],
    }
    url = f"/api/v1/companies/{shop.company_id}/written-down"
    first = Browser(app).post(url, body)
    assert first.status_code in (200, 201), first.get_json()

    saved = talk_of(app, shop.company_id)["messages"][-1]["card"]["saved"]
    assert [(each["card"], each["undone"]) for each in saved] == [
        (first.get_json()["items"][0]["card"], False)
    ]

    second = Browser(app).post(url, body)
    assert second.status_code == 200
    assert db.session.query(WrittenDown).count() == 1

    undo = Browser(app).post(f"{url}/{saved[0]['id']}/undo", {"because": "typed twice"})
    assert undo.status_code == 200, undo.get_json()
    saved = talk_of(app, shop.company_id)["messages"][-1]["card"]["saved"]
    assert [(each["undone"], each["undone_because"]) for each in saved] == [(True, "typed twice")]


def test_not_right_is_kept_and_only_for_the_owners_own_message(app, shop, model, owner_id):
    from talking import Browser

    from conftest import make_user

    answer = model.tell(shop.company_id, owner_id, "Paid 2,000 for rent yesterday")
    url = f"/api/v1/companies/{shop.company_id}/talk/messages/{answer.id}/drop-card"
    assert talk_of(app, shop.company_id)["messages"][-1]["card_dropped"] is False

    make_user(app, email="stranger@example.com")
    assert Browser(app, "stranger@example.com").post(url, {}).status_code == 404

    dropped = Browser(app).post(url, {})
    assert dropped.status_code == 200, dropped.get_json()
    assert dropped.get_json()["card_dropped"] is True
    assert talk_of(app, shop.company_id)["messages"][-1]["card_dropped"] is True
    assert db.session.query(WrittenDown).count() == 0


def test_not_right_on_a_message_that_is_not_there(app, shop):
    from talking import Browser

    url = f"/api/v1/companies/{shop.company_id}/talk/messages/{uuid.uuid4()}/drop-card"
    assert Browser(app).post(url, {}).status_code == 404
