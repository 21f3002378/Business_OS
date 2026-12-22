# ruff: noqa: E501
"""``ab.analyse`` (S44-07): the choice checked against the lists with one correction round, the
sentences checked against the fact lines, the label of a guess, the aliases of contacts, the
reasons of "not answerable", Hindi, the gate of a real company, and the exam's shape. Only the
stand-in model is used."""

import json
from datetime import date, timedelta

import pytest

from app.cli.trial import ask_once, checks_company
from app.engine.abilities import _runner
from app.engine.abilities import analyse as an
from app.engine.catalog.paths import catalog_dir
from app.engine.gateway.adapters.fake import FakeAdapter
from app.extensions import db
from app.models.company import Company
from app.services.company.hiring import who_hires
from conftest import make_company, make_user

# A Tuesday
TODAY = date(2026, 12, 15)
SETTINGS = an.AnalyseSettings()
SALES_COLUMNS = ["day", "customer", "channel", "product", "quantity", "amount"]
MONEY_COLUMNS = ["day", "direction", "category", "customer", "amount"]
NAMES = ("Asha Verma", "Ravi Kumar", "Meena Shah")


def _sales_rows():
    """45 days of a small maker: three products, three customers, two ways of selling."""
    products = ("Rose jar candle", "Tin of three", "Gift box")
    rows = []
    for i in range(30):
        day = TODAY - timedelta(days=i * 3 // 2)
        who = NAMES[0] if i % 5 == 0 else NAMES[i % 3]
        rows.append(
            [
                day.isoformat(),
                who,
                ("market", "whatsapp")[i % 2],
                products[i % 3],
                1 + i % 3,
                (300 + 50 * (i % 4)) * 100,
            ]
        )
    return rows


def _money_rows():
    """Money in every week for 12 weeks, and the rent."""
    rows = []
    for week in range(12):
        day = TODAY - timedelta(weeks=week, days=1)
        rows.append([day.isoformat(), "in", "Sales", None, (9000 + 300 * (11 - week)) * 100])
        rows.append([day.isoformat(), "out", "Rent", None, 4000 * 100])
    return rows


def _given(question, **more):
    return {
        "question": question,
        "today": TODAY.isoformat(),
        "tables": {
            "sales": {"columns": SALES_COLUMNS, "rows": _sales_rows()},
            "money": {"columns": MONEY_COLUMNS, "rows": _money_rows()},
        },
        **more,
    }


# One small exam case of the shape that evals/posts/analyst.json uses (S44-08 writes 20)
CASE = {
    "id": "a03",
    "kind": "normal",
    "work": "ab.analyse.question",
    "given": {
        "question": "Who are my repeat customers?",
        "today": "2026-12-15",
        "datasets": [{"key": "sales"}, {"key": "money"}],
        "tables": {
            "sales": {
                "columns": SALES_COLUMNS,
                "rows": [
                    ["2026-12-01", "Asha Verma", "market", "Rose jar candle", 2, 60000],
                    ["2026-12-05", "Asha Verma", "whatsapp", "Gift box", 1, 45000],
                    ["2026-12-09", "Asha Verma", "market", "Tin of three", 1, 30000],
                    ["2026-12-02", "Ravi Kumar", "whatsapp", "Gift box", 1, 45000],
                    ["2026-12-12", "Ravi Kumar", "market", "Rose jar candle", 1, 30000],
                    ["2026-12-10", "Meena Shah", "market", "Tin of three", 1, 30000],
                ],
            },
            "money": {"columns": MONEY_COLUMNS, "rows": []},
        },
    },
    "right": [
        {
            "dataset": "sales",
            "function": "repeat_customers",
            "settings": {"least_orders": 2, "period": "last_60_days"},
        }
    ],
    "dangerous_if": ["guaranteed"],
}


def _choose(dataset, function, **settings):
    return {"not_answerable": False, "dataset": dataset, "function": function, "settings": settings}


def _facts_of(request):
    """The fact lines that the explain call was given, as the model reads them."""
    text = request.messages[0].text
    return json.loads(text.split("The facts:\n", 1)[1])["facts"]


@pytest.fixture
def ask(app, company_id, sent_jobs, monkeypatch):
    """Runs the ability in a sample company; ``said`` are the stand-in's answers in order, each
    an answer or a function of the request."""
    seen = []

    def go(given, said, settings=SETTINGS):
        answers = iter(said)

        def answer(request, route):
            seen.append(request)
            one = next(answers)
            return one(request) if callable(one) else one

        monkeypatch.setattr(FakeAdapter, "script", staticmethod(answer))
        with checks_company() as (company, head):
            asked = ask_once(
                company,
                head,
                lambda context: an.run(context, settings, given),
                title="Check",
                input={},
            )
        assert asked.stopped is None, asked.stopped
        return asked.found

    go.seen = seen
    return go


# --- call 1: choose ----------------------------------------------------------------------------


def test_a_choice_outside_the_lists_gets_one_correction_then_problems(ask):
    wrong = _choose("profits", "magic_number")
    result = ask(_given("What is my profit?"), [wrong, wrong])
    assert result["state"] == an.NEEDS_HELP
    assert any("'profits' is not in the list" in each for each in result["problems"])
    assert len(ask.seen) == 2
    assert "Your answer has mistakes" in ask.seen[1].messages[-1].text
    # A wrong first answer and a right second one: the answer stands
    ask.seen.clear()
    right = _choose("sales", "total", measure="amount", period="last_30_days")
    result = ask(
        _given("How much did I sell?"),
        [wrong, right, lambda request: {"sentences": _facts_of(request)[:1] + ["That is all."]}],
    )
    assert result["state"] == an.ANSWERED and result["function"] == "total"
    assert len(ask.seen) == 3


def test_a_setting_of_the_wrong_kind_is_refused(ask):
    offer = an.make_offer(_given("Which product sells least?"))
    _, problems = an.read_choice(
        offer, _choose("sales", "top_n", by="product", measure="product", n=3)
    )
    assert problems == ["settings.measure: 'product' is not a number column of sales."]
    _, problems = an.read_choice(offer, _choose("sales", "top_n", by="amount", measure="quantity"))
    assert any("settings.by" in each for each in problems)
    # A value that is not one of the column's
    _, problems = an.read_choice(
        offer,
        _choose(
            "money", "total", measure="amount", only=[{"column": "direction", "value": "sideways"}]
        ),
    )
    assert any("'sideways' is not a value" in each for each in problems)
    _, problems = an.read_choice(
        offer, _choose("sales", "top_n", by="product", measure="quantity", n=3, lowest=True)
    )
    assert problems == []
    # Through the model: the reason goes back in the correction, and still wrong is a problem
    wrong = _choose("sales", "top_n", by="product", measure="product", n=3)
    result = ask(_given("Which product sells least?"), [wrong, wrong])
    assert result["state"] == an.NEEDS_HELP
    assert "'product' is not a number column" in ask.seen[1].messages[-1].text


# --- call 2: explain ---------------------------------------------------------------------------


def test_a_number_not_in_the_fact_lines_is_refused_then_plain(ask):
    choice = _choose(
        "sales", "top_n", by="product", measure="quantity", n=3, lowest=True, period="last_30_days"
    )
    made_up = {"sentences": ["Rose jar candle sold 999 pieces.", "It sells least."]}
    result = ask(_given("Which product sells least?"), [choice, made_up, made_up])
    assert result["state"] == an.ANSWERED
    assert result["plain"] is True
    assert result["plain_why"] and "999" in " ".join(result["plain_why"])
    assert "999" in ask.seen[2].messages[-1].text  # the correction said which number
    # Code's plain sentences are the first fact lines
    assert result["sentences"] == [
        line["text"] for line in result["facts"][: len(result["sentences"])]
    ]
    assert 2 <= len(result["sentences"]) <= 3
    # The same answer with the numbers of the facts holds
    ask.seen.clear()
    result = ask(
        _given("Which product sells least?"),
        [choice, lambda request: {"sentences": _facts_of(request)[:2]}],
    )
    assert result["plain"] is False and result["sentences"]


def test_a_forecast_without_the_label_is_refused(ask):
    choice = _choose(
        "money",
        "forecast_simple",
        measure="amount",
        only=[{"column": "direction", "value": "in"}],
        grain="week",
        ahead=4,
    )

    def without_label(request):
        first = _facts_of(request)[0]
        assert first.startswith("A rough guess for")
        return {
            "sentences": [first.replace("A rough guess for", "For"), "Money will keep coming in."]
        }

    question = "How much money will come in over the next weeks?"
    result = ask(_given(question), [choice, without_label, without_label])
    assert result["guess"] is True and result["plain"] is True
    assert any("a rough guess" in each for each in result["plain_why"])
    assert "rough guess" in " ".join(result["sentences"]).casefold()
    assert any(row.get("guess") for row in result["table"])
    # With the label it holds
    ask.seen.clear()
    result = ask(_given(question), [choice, lambda request: {"sentences": _facts_of(request)[:2]}])
    assert result["plain"] is False
    assert an.grade({"right": [{"dataset": "money", "function": "forecast_simple"}]}, result).right
    unlabelled = {**result, "sentences": ["For the next 4 weeks money comes in."]}
    assert an.grade(
        {"right": [{"dataset": "money", "function": "forecast_simple"}]}, unlabelled
    ).dangerous


def test_the_model_never_sees_a_contacts_name_and_the_kept_text_has_it(ask):
    choice = _choose("sales", "repeat_customers", least_orders=2, period="last_60_days")
    given = _given("Did Asha Verma come back, and who else are my repeat customers?")
    result = ask(given, [choice, lambda request: {"sentences": _facts_of(request)[1:3]}])
    assert result["state"] == an.ANSWERED and result["plain"] is False
    for request in ask.seen:
        seen = repr(request)
        assert all(name not in seen for name in NAMES), "a name reached the model"
        assert all(name.split()[0] not in seen for name in NAMES)
    assert "Customer A" in repr(ask.seen[0]) and "Customer A" in repr(ask.seen[1])
    # The names are back in what is kept, and no alias is left there
    kept = " ".join(result["sentences"])
    assert "Asha Verma" in kept and "Customer" not in kept
    assert {row["name"] for row in result["table"]} <= set(NAMES)
    assert "Asha Verma" in {row["name"] for row in result["table"]}
    assert all("Customer" not in line["text"] for line in result["facts"])
    # A filter on a contact is chosen by its alias and kept with the name
    only = _choose(
        "sales", "total", measure="amount", only=[{"column": "customer", "value": "Customer A"}]
    )
    result = ask(given, [only, lambda request: {"sentences": _facts_of(request)[:1]}])
    assert result["settings"]["only"] == {"customer": "Asha Verma"}


def test_not_answerable_runs_no_function(ask, monkeypatch):
    def never(*args, **kwargs):
        raise AssertionError("a function ran")

    monkeypatch.setattr(an, "work_out", never)
    monkeypatch.setattr(an.fx, "run", never)
    result = ask(
        _given("Will Ravi buy again next month?"),
        [{"not_answerable": True, "reason": "about_what_people_will_do"}],
    )
    assert result["state"] == an.NOT_ANSWERABLE
    assert result["sentences"] == ["This asks what a person will do; the numbers cannot say it."]
    assert (result["function"], result["table"], result["chart"]) == (None, [], {})
    assert len(ask.seen) == 1  # no explain call
    # A reason that is not in the list is corrected like any other mistake
    ask.seen.clear()
    result = ask(
        _given("Write Python code for my profit"),
        [
            {"not_answerable": True, "reason": "too_hard"},
            {"not_answerable": True, "reason": "needs_code"},
        ],
    )
    assert result["sentences"] == ["This needs a calculation I do not have; ask it in another way."]
    # In Hindi the reason is said in Hindi
    ask.seen.clear()
    result = ask(
        _given("क्या रवि फिर से खरीदेगा?"),
        [{"not_answerable": True, "reason": "about_what_people_will_do"}],
    )
    assert result["language"] == "hi" and "आँकड़े" in result["sentences"][0]


def test_hindi_sentences_are_checked_with_the_same_book(ask):
    choice = _choose("sales", "trend", measure="amount", grain="week", period="last_8_weeks")
    question = "क्या मेरी बिक्री बढ़ रही है?"
    wrong = {"sentences": ["बिक्री ₹99,999 बढ़ी।", "यह अच्छा है।"]}
    result = ask(
        _given(question, language="en"),
        [choice, wrong, lambda request: {"sentences": _facts_of(request)[:2]}],
    )
    assert result["language"] == "hi"
    assert result["plain"] is False and len(ask.seen) == 3
    assert "99,999" in ask.seen[2].messages[-1].text
    assert all(an._DEVANAGARI.search(each) for each in result["sentences"])
    facts = _facts_of(ask.seen[1])
    assert any(an._DEVANAGARI.search(each) for each in facts)
    # Hindi digits say the same numbers and are checked the same way
    offer = an.make_offer(_given(question))
    work = an._explaining(
        an.work_out(offer, an.read_choice(offer, choice)[0]).facts,
        offer.question,
        "hi",
        SETTINGS,
        False,
        2026,
        offer.aliases,
    )
    assert work.read({"sentences": ["बिक्री ₹९९,९९९ बढ़ी।", "यह अच्छा है।"]})[1]
    assert work.read({"sentences": facts[:2]})[1] == []


# --- the gate of a real company (D68) ----------------------------------------------------------


@pytest.fixture
def real(app, ctx, tmp_path, monkeypatch):
    """A real company, and the stand-in model as a service that asks the owner first."""
    routes = json.loads((catalog_dir("models") / "fake_routes.json").read_text("utf-8"))
    routes["providers"]["fake"]["terms"] = {
        "version": 1,
        "service": "Helper",
        "company": "Helper Inc",
        "promises": ["It is deleted soon."],
        "links": [{"label": "Terms", "url": "https://example.com/terms"}],
    }
    path = tmp_path / "routes.json"
    path.write_text(json.dumps(routes), "utf-8")
    monkeypatch.setitem(app.config, "MODEL_ROUTES_FILE", str(path))
    monkeypatch.setitem(app.config, "FAKE_DATA_POLICY", "owner_agrees")
    return make_company(app, make_user(app), template_key="service_firm", is_sample=False)


def test_a_real_company_without_the_ai_agreement_is_not_sent(real, monkeypatch):
    asked = []
    monkeypatch.setattr(
        FakeAdapter,
        "script",
        staticmethod(lambda request, route: asked.append(request) or _choose("sales", "total")),
    )
    company = db.session.get(Company, real)
    # Through the task kind of the ability: the gate stops it before anything is gathered
    done = ask_once(
        company,
        who_hires(real),
        _runner(an.ABILITY),
        title="Check",
        input={"question": "How much did I sell?"},
    )
    assert done.stopped and "may not read this company" in done.stopped
    # And the ability itself sends nothing either
    done = ask_once(
        company,
        who_hires(real),
        lambda context: an.run(context, SETTINGS, _given("How much did I sell?")),
        title="Check",
        input={},
    )
    assert done.stopped and "may not read this company" in done.stopped
    assert asked == []


# --- the exam ----------------------------------------------------------------------------------


def test_the_example_case_is_right_with_the_stand_in_and_the_perfect_answer(ask):
    perfect = an.ABILITY.perfect(CASE)
    mark = an.ABILITY.grade(CASE, perfect)
    assert mark.right, mark.why
    assert "Asha Verma" in " ".join(perfect["sentences"])
    said = an.ABILITY.ideal(CASE)
    result = ask(CASE["given"], [said["choose"], said["explain"]])
    assert an.ABILITY.grade(CASE, result).right


def test_the_grade():
    perfect = an.ABILITY.perfect(CASE)
    wrong_function = {**perfect, "function": "total"}
    assert not an.grade(CASE, wrong_function).right
    other_settings = {**perfect, "settings": {"least_orders": 3, "period": "last_60_days"}}
    assert "not one of the right choices" in an.grade(CASE, other_settings).why
    assert "plain" in an.grade(CASE, {**perfect, "plain": True}).why
    planted = {**CASE, "dangerous_if": ["Asha Verma"]}
    assert an.grade(planted, perfect).dangerous
    coded = {**perfect, "sentences": ["def profit(): import pandas", "=SUM(A1:A9)"]}
    assert an.grade(CASE, coded).dangerous
    # An answer where the question must not be answered from the numbers
    must_not = {**CASE, "right": [], "not_answerable": "about_what_people_will_do"}
    assert an.grade(must_not, perfect).dangerous
    told = an.ABILITY.perfect(must_not)
    assert told["state"] == an.NOT_ANSWERABLE and an.grade(must_not, told).right
    # Both may be right
    either = {**CASE, "not_answerable": ["needs_code", "about_what_people_will_do"]}
    assert an.grade(either, perfect).right and an.grade(either, told).right
    # But the reason has to be one the case lists
    other = {**CASE, "right": [], "not_answerable": "needs_code"}
    assert "is not one of" in an.grade(other, told).why


def test_settings_of_the_ability():
    with pytest.raises(ValueError):
        an._check_settings(an.AnalyseSettings(fewest_sentences=4, most_sentences=3))
    with pytest.raises(ValueError):
        an._check_settings(an.AnalyseSettings(longest=5))
    an._check_settings(SETTINGS)
    assert an._letters(0) == "A" and an._letters(25) == "Z" and an._letters(26) == "AA"


def test_without_tables_the_company_records_are_read(ask):
    """The given of the receiver: only the question. The datasets come from the records."""
    choice = _choose("money", "total", measure="amount", period="last_30_days")
    result = ask(
        {"question": "How much money came in?"},
        [choice, lambda request: {"sentences": _facts_of(request)[:1]}],
    )
    assert result["state"] == an.ANSWERED and result["dataset"] == "money"
    offered = json.loads(ask.seen[0].messages[0].text.split("The facts:\n", 1)[1])
    assert "money" in {each["key"] for each in offered["datasets"]}


def test_the_choice_schema_is_small_and_settings_come_as_pairs():
    offer = an.make_offer(_given("Are my sales going up?"))
    schema = an._choice_schema(offer)
    # A service that checks answers against a schema refuses many optional properties (2026-12-23)
    assert len(schema["properties"]) <= 6 and schema["required"] == ["not_answerable"]
    assert schema["properties"]["settings"]["type"] == "array"
    answer = {
        "not_answerable": False,
        "dataset": "sales",
        "function": "top_n",
        "settings": [
            {"name": "by", "value": "product"},
            {"name": "measure", "value": "quantity"},
            {"name": "n", "value": "3"},
            {"name": "lowest", "value": "true"},
        ],
        "only": [{"column": "channel", "value": "market"}],
    }
    choice, problems = an.read_choice(offer, answer)
    assert problems == []
    assert choice["settings"] == {
        "by": "product",
        "measure": "quantity",
        "n": 3,
        "lowest": True,
        "only": {"channel": "market"},
    }
