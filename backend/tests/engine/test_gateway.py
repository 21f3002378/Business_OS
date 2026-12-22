"""S3-08, S3-10, S3-11: tiers, substitutes, prices, limits and the data rule."""

import re
import threading
import time
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

import pytest
from pydantic import ValidationError
from sqlalchemy import func, select, update

from app.config import BACKEND_DIR, ConfigError, build_config
from app.core.task_kinds import NeedsHelp, TaskContext, TryAgainLater, WaitUntil
from app.engine import gateway
from app.engine.catalog.paths import catalog_dir
from app.engine.gateway.adapters.fake import FakeAdapter
from app.engine.gateway.limits import next_quota_day, quota_used_up
from app.engine.gateway.routes import RoutesFile, load_routes, routes_for
from app.engine.gateway.types import (
    InvalidRequest,
    ModelGone,
    ModelRequest,
    QuotaUsedUp,
    RateLimited,
    Refused,
    ToolResult,
    ToolSpec,
    Transient,
    Usage,
    UserText,
)
from app.extensions import db
from app.models.company import Company
from app.models.work import RunStep
from app.services.work import tasks
from crew import make_spec

ASK = ModelRequest(tier="standard", system="You help.", messages=(UserText("Hello?"),))


@pytest.fixture
def context(crew) -> TaskContext:
    claim = tasks.claim_task(crew.task(crew.hire()))
    return TaskContext(
        company_id=claim.company_id,
        task_id=claim.task_id,
        run_id=claim.run_id,
        member_id=claim.member_id,
        type=claim.type,
        input={},
        attempt=1,
        spec=make_spec(),
        deadline=time.monotonic() + 300,
    )


@pytest.fixture
def fake(monkeypatch):
    """``fake(script)`` decides what the stand-in model says; returns the models asked."""

    def install(script):
        asked = []

        def answer(request, route):
            asked.append(route.model)
            return script(request, route)

        monkeypatch.setattr(FakeAdapter, "script", staticmethod(answer))
        return asked

    return install


def busy_unless(model: str, error=Transient):
    def script(request, route):
        if route.model != model:
            raise error("503 high demand")
        return "Hello."

    return script


def steps() -> list[RunStep]:
    return list(db.session.scalars(select(RunStep).order_by(RunStep.seq)))


# --- S3-08: routes ---------------------------------------------------------------------------


def test_no_model_name_or_address_is_in_the_code():
    names = set()
    for file in (catalog_dir("models")).glob("*routes.json"):
        names |= set(load_routes(file).models)
    names |= {name.removeprefix("gemini-") for name in names}
    pattern = re.compile("|".join(map(re.escape, names)) + r"|googleapis\.com")
    found = [
        f"{path.name}: {line.strip()}"
        for path in (BACKEND_DIR / "app").rglob("*.py")
        for line in path.read_text(encoding="utf-8").splitlines()
        if pattern.search(line)
    ]
    assert found == []


def test_the_agreed_models_serve_each_tier(app):
    """Decision D34: the small model first while we test."""
    data = load_routes(catalog_dir("models") / "routes.json")

    assert {
        tier: [(r.model, r.thinking) for r in routes] for tier, routes in data.tiers.items()
    } == {
        "fast": [("gemini-3.5-flash-lite", "minimal")],
        "standard": [
            ("gemini-3.5-flash-lite", "low"),
            ("gemini-4-hydrogen", "low"),
            ("gemini-3.8-flash", "low"),
        ],
        "reasoning": [
            ("gemini-3.5-flash-lite", "high"),
            ("gemini-4-hydrogen", "high"),
            ("gemini-3.8-flash", "high"),
        ],
    }


@pytest.mark.parametrize(
    ("day", "cost"), [(date(2026, 12, 31), 4_500_000), (date(2027, 1, 1), 9_000_000)]
)
def test_a_price_changes_on_its_day(day, cost):
    """3.8 Flash costs half until the end of 2026."""
    model = load_routes(catalog_dir("models") / "routes.json").models["gemini-3.8-flash"]

    assert model.price_on(day).cost_micros(Usage(1_000_000, 0, 1_000_000)) == cost


def test_cached_input_is_cheaper_and_a_fraction_counts_as_a_whole():
    model = load_routes(catalog_dir("models") / "routes.json").models["gemini-4-hydrogen"]
    price = model.price_on(date(2026, 12, 13))

    assert price.tokens_cached == Decimal("0.075")
    assert price.cost_micros(Usage(tokens_in=1000, tokens_cached=400, tokens_out=10)) == 1005
    assert price.cost_micros(Usage(tokens_in=1)) == 2


@pytest.mark.parametrize(
    "broken",
    [
        {"tiers": {"fast": [{"model": "nobody"}]}},
        {"tiers": {}},
        {"models": {"m": {"provider": "nobody", "prices": []}}},
        {"secret": "x"},
    ],
)
def test_a_broken_routes_file_is_refused(broken):
    good = load_routes(catalog_dir("models") / "fake_routes.json").model_dump(mode="json")
    with pytest.raises(ValidationError):
        RoutesFile.model_validate(good | broken)


def test_a_call_goes_to_the_tiers_first_model_and_is_recorded(context, fake):
    asked = fake(lambda request, route: "Hello.")

    answer = gateway.complete(ASK, context)

    assert asked == ["fake-large"]
    assert (answer.turn.text, answer.provider, answer.cost_micros) == ("Hello.", "fake", 700)
    [step] = steps()
    assert (step.kind, step.tier, step.provider, step.model) == (
        "model",
        "standard",
        "fake",
        "fake-large",
    )
    assert (step.tokens_in, step.tokens_out, step.cost_micros) == (100, 50, 700)
    assert step.latency_ms is not None
    assert step.input["messages"] == [{"text": "Hello?"}]
    assert step.output == {"answer": "Hello."}


@pytest.mark.parametrize("error", [Transient, RateLimited, QuotaUsedUp, ModelGone])
def test_the_next_model_answers_when_the_first_cannot(context, fake, error):
    asked = fake(busy_unless("fake-small", error))

    answer = gateway.complete(ASK, context)

    assert asked == ["fake-large", "fake-small"]
    assert answer.turn.model == "fake-small"
    assert [(s.model, s.error, s.cost_micros) for s in steps()] == [
        ("fake-large", f"{error.__name__}: 503 high demand", 0),
        ("fake-small", None, 350),
    ]


def test_a_conversation_stays_with_the_model_that_answered(context, fake):
    tool = ToolSpec("look", "Look.", {"type": "object", "properties": {}})
    first_busy = busy_unless("fake-small")

    def script(request, route):
        if len(request.messages) == 1:
            first_busy(request, route)
            return [("look", {})]
        return "Done."

    asked = fake(script)
    request = replace(ASK, tools=(tool,))
    turn = gateway.complete(request, context).turn
    result = ToolResult(turn.model, turn.tool_calls[0], {"seen": 1})
    gateway.complete(replace(request, messages=(*ASK.messages, turn, result)), context)

    assert asked == ["fake-large", "fake-small", "fake-small"]
    # The record shows only what was new
    assert steps()[-1].input == {"messages": [{"tool": "look", "output": {"seen": 1}}]}


@pytest.mark.parametrize("error", [InvalidRequest, Refused])
def test_an_error_that_cannot_improve_asks_no_other_model(context, fake, error):
    asked = fake(busy_unless("nobody", error))

    with pytest.raises(NeedsHelp) as stopped:
        gateway.complete(ASK, context)

    assert stopped.value.reason == error.reason
    assert asked == ["fake-large"]


def test_when_every_model_is_busy_the_task_tries_later(context, fake):
    fake(busy_unless("nobody"))

    with pytest.raises(TryAgainLater, match="busy"):
        gateway.complete(ASK, context)


def test_when_every_free_limit_is_used_up_the_task_waits_for_the_reset(context, fake):
    fake(busy_unless("nobody", QuotaUsedUp))

    with pytest.raises(WaitUntil) as waiting:
        gateway.complete(ASK, context)

    assert timedelta(0) < waiting.value.until - datetime.now(UTC) <= timedelta(days=1, minutes=6)


def test_a_model_without_quota_is_not_asked_again_until_its_day_starts(context, fake):
    asked = fake(busy_unless("fake-small", QuotaUsedUp))

    for _ in range(3):
        assert gateway.complete(ASK, context).turn.model == "fake-small"
    assert asked == ["fake-large", "fake-small", "fake-small", "fake-small"]

    large = routes_for("standard")[0]
    today = datetime.now(UTC)
    assert quota_used_up(large, now=today)
    assert not quota_used_up(large, now=today + timedelta(days=1))


def test_googles_day_starts_at_midnight_in_california():
    now = datetime(2026, 12, 13, 6, tzinfo=UTC)  # 22:00 on the 12th there

    assert next_quota_day(now, "America/Los_Angeles") == datetime(2026, 12, 13, 8, 5, tzinfo=UTC)


def test_when_every_model_is_gone_a_person_has_to_look(context, fake):
    fake(busy_unless("nobody", ModelGone))

    with pytest.raises(NeedsHelp, match="no longer available"):
        gateway.complete(ASK, context)


def test_no_call_starts_after_the_deadline(context, fake):
    asked = fake(lambda request, route: "Hello.")
    context.deadline = time.monotonic() + 1

    with pytest.raises(NeedsHelp, match="longer"):
        gateway.complete(ASK, context)
    assert asked == []


# --- S3-10: limits ---------------------------------------------------------------------------


def limit(app, monkeypatch, **values):
    for name, value in values.items():
        monkeypatch.setitem(app.config, name, value)


def test_the_call_after_the_task_limit_is_not_made(app, context, fake, monkeypatch):
    limit(app, monkeypatch, LIMIT_CALLS_PER_TASK=3)
    asked = fake(lambda request, route: "Hello.")
    for _ in range(3):
        gateway.complete(ASK, context)

    with pytest.raises(NeedsHelp, match="within 3 questions"):
        gateway.complete(ASK, context)
    assert len(asked) == len(steps()) == 3


def test_a_job_description_may_lower_a_limit_but_not_raise_it(app, context, fake, monkeypatch):
    limit(app, monkeypatch, LIMIT_CALLS_PER_TASK=2)
    fake(lambda request, route: "Hello.")
    context.spec = make_spec(limits={"max_model_calls": 50})
    gateway.complete(ASK, context)
    context.spec = make_spec(limits={"max_model_calls": 1})
    with pytest.raises(NeedsHelp, match="within 1 "):
        gateway.complete(ASK, context)
    context.spec = make_spec(limits={"max_model_calls": 50})
    gateway.complete(ASK, context)
    with pytest.raises(NeedsHelp, match="within 2 "):
        gateway.complete(ASK, context)


@pytest.mark.parametrize(
    ("name", "value", "words"),
    [
        ("LIMIT_CALLS_PER_DAY", 1, "1 AI calls per day"),
        ("LIMIT_EMPLOYEE_DAY_MICROS", 41_500, "This employee's AI budget for today \\(\\$0.04\\)"),
        ("LIMIT_DAY_MICROS", 41_500, "The AI budget for today"),
        ("LIMIT_MONTH_MICROS", 41_500, "The AI budget for this month"),
    ],
)
def test_a_reached_limit_waits_until_tomorrow_and_says_why(
    app, context, fake, monkeypatch, name, value, words
):
    """One call is booked at 40,988 (4,096 tokens at 10 and the question) and costs 700."""
    limit(app, monkeypatch, **{name: value})
    asked = fake(lambda request, route: "Hello.")
    gateway.complete(ASK, context)

    with pytest.raises(WaitUntil, match=words) as waiting:
        gateway.complete(ASK, context)

    assert len(asked) == len(steps()) == 1
    assert timedelta(0) < waiting.value.until - datetime.now(UTC) <= timedelta(days=1)


def test_one_owner_cannot_use_up_the_calls_of_the_day(app, context, fake):
    """The limit for one owner (sprint 13): the setting of the app, or the wallet's own."""
    from app.models.company import Membership
    from app.models.credits import Wallet
    from app.services.accounts import app_settings

    owner = db.session.scalar(
        select(Membership.user_id).where(
            Membership.company_id == context.company_id, Membership.role == "owner"
        )
    )
    app_settings.put("owner_calls_a_day", 2, by_id=owner)
    db.session.commit()
    fake(lambda request, route: "Hello.")
    gateway.complete(ASK, context)
    gateway.complete(ASK, context)

    with pytest.raises(WaitUntil, match="Your limit of 2 AI calls per day"):
        gateway.complete(ASK, context)

    db.session.add(Wallet(user_id=owner, calls_a_day=5))
    db.session.commit()
    gateway.complete(ASK, context)


def test_yesterdays_calls_do_not_count_today_but_count_this_month(app, context, fake, monkeypatch):
    limit(app, monkeypatch, LIMIT_CALLS_PER_DAY=1, LIMIT_MONTH_MICROS=10**9)
    fake(lambda request, route: "Hello.")
    gateway.complete(ASK, context)
    now = datetime.now(UTC)
    db.session.execute(update(RunStep).values(created_at=now - timedelta(days=1)))
    db.session.commit()

    gateway.complete(ASK, context)

    assert len(steps()) == 2


def test_two_workers_at_once_cannot_pass_a_limit_together(app, context, fake, monkeypatch):
    limit(app, monkeypatch, LIMIT_CALLS_PER_DAY=3)
    asked = fake(lambda request, route: "Hello.")
    db.session.commit()
    workers = 8
    together = threading.Barrier(workers)
    ends = []

    def work():
        with app.app_context():
            together.wait()
            try:
                gateway.complete(ASK, context)
                ends.append("answered")
            except WaitUntil:
                ends.append("waits")
            db.session.remove()

    threads = [threading.Thread(target=work) for _ in range(workers)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert sorted(ends) == ["answered"] * 3 + ["waits"] * 5
    assert len(asked) == 3


def test_a_call_is_booked_at_its_highest_cost_until_it_ends(context, fake):
    """If the worker dies during a call, the booking stays and the limit still holds."""
    booked = []

    def script(request, route):
        with db.engine.connect() as other:
            booked.append(other.scalar(select(func.sum(RunStep.cost_micros))))
        return "Hello."

    fake(script)
    gateway.complete(ASK, context)

    assert booked[0] >= 4096 * 10
    assert steps()[0].cost_micros == 700


@pytest.mark.parametrize("value", ["-1", "lots", "NaN"])
def test_a_limit_that_makes_no_sense_stops_the_start(app, monkeypatch, value):
    monkeypatch.setenv("LIMIT_DAY_USD", value)

    with pytest.raises(ConfigError, match="LIMIT_DAY_USD"):
        build_config("testing")


# --- S3-11: the data rule --------------------------------------------------------------------


def make_real(context) -> None:
    db.session.execute(
        update(Company).where(Company.id == context.company_id).values(is_sample=False)
    )
    db.session.commit()


def test_a_real_company_is_refused_before_anything_is_sent(context, fake):
    asked = fake(lambda request, route: "Hello.")
    make_real(context)

    with pytest.raises(NeedsHelp, match="you have not allowed it"):
        gateway.complete(ASK, context)

    assert (asked, steps()) == ([], [])


def test_the_rule_is_set_per_provider(app, context, fake, monkeypatch):
    asked = fake(lambda request, route: "Hello.")
    make_real(context)
    monkeypatch.setitem(app.config, "GEMINI_DATA_POLICY", "all")
    with pytest.raises(NeedsHelp):
        gateway.complete(ASK, context)

    monkeypatch.setitem(app.config, "FAKE_DATA_POLICY", "all")
    gateway.complete(ASK, context)
    assert asked == ["fake-large"]


@pytest.mark.parametrize(
    ("name", "first"),
    [("GEMINI_DATA_POLICY", "sample_only"), ("CLAUDE_DATA_POLICY", "owner_agrees")],
)
def test_no_service_starts_with_every_company(app, monkeypatch, name, first):
    assert app.config[name] == first
    monkeypatch.setenv(name, "everything")
    with pytest.raises(ConfigError, match=name):
        build_config("testing")


def test_tests_use_the_fake_model_for_every_tier(app, ctx):
    tiers = ("fast", "standard", "reasoning")

    assert {route.provider.adapter for tier in tiers for route in routes_for(tier)} == {"fake"}


# --- S5-25: a model on our own computer -----------------------------------------------------------


@pytest.fixture
def at_home(app, monkeypatch):
    """The settings file of LM Studio; the stand-in answers in its place."""
    from app.engine.gateway import adapters

    monkeypatch.setitem(
        app.config, "MODEL_ROUTES_FILE", catalog_dir("models") / "lm_studio_routes.json"
    )
    monkeypatch.setitem(adapters._adapters, "lm_studio", FakeAdapter)


def test_local_calls_are_free_and_not_counted(app, context, fake, at_home, monkeypatch):
    fake(lambda request, route: "Hello.")
    for limit in ("LIMIT_CALLS_PER_DAY", "LIMIT_DAY_MICROS", "LIMIT_EMPLOYEE_DAY_MICROS"):
        monkeypatch.setitem(app.config, limit, 0)

    assert gateway.complete(ASK, context).cost_micros == 0
    assert gateway.complete(ASK, context).provider == "local_lm_studio"

    # Back to the service outside: one call is allowed, and the two at home took nothing of it
    fake_routes = catalog_dir("models") / "fake_routes.json"
    monkeypatch.setitem(app.config, "MODEL_ROUTES_FILE", fake_routes)
    for limit in ("LIMIT_DAY_MICROS", "LIMIT_EMPLOYEE_DAY_MICROS"):
        monkeypatch.setitem(app.config, limit, 1_000_000)
    monkeypatch.setitem(app.config, "LIMIT_CALLS_PER_DAY", 1)
    gateway.complete(ASK, context)
    with pytest.raises(WaitUntil):
        gateway.complete(ASK, context)


def test_a_task_cannot_ask_a_local_model_for_ever(app, context, fake, at_home, monkeypatch):
    fake(lambda request, route: "Hello.")
    monkeypatch.setitem(app.config, "LIMIT_CALLS_PER_TASK", 2)
    gateway.complete(ASK, context)
    gateway.complete(ASK, context)

    with pytest.raises(NeedsHelp):
        gateway.complete(ASK, context)


def test_a_local_model_may_see_a_real_company(context, fake, at_home):
    fake(lambda request, route: "Hello.")
    db.session.execute(update(Company).values(is_sample=False))
    db.session.commit()

    assert gateway.complete(ASK, context).turn.text == "Hello."


def test_with_lm_studio_closed_the_task_waits(context, fake, at_home):
    def closed(request, route):
        raise Transient("ConnectError")

    fake(closed)
    with pytest.raises(TryAgainLater, match="busy or not reachable"):
        gateway.complete(ASK, context)


@pytest.mark.parametrize(
    ("key", "url", "local", "good"),
    [
        ("local_lm_studio", "http://localhost:1234/v1", True, True),
        ("local_lm_studio", "http://192.168.1.20:1234/v1", True, True),
        ("local_lm_studio", "https://models.example.com/v1", True, False),
        ("local_lm_studio", "http://8.8.8.8/v1", True, False),
        # Its calls would be left out of the limits, or counted although they are free
        ("local_lm_studio", "https://models.example.com/v1", False, False),
        ("lm_studio", "http://localhost:1234/v1", True, False),
    ],
)
def test_only_our_own_computer_is_local(key, url, local, good):
    """Local models see real companies and have no limits, so the file cannot claim it wrongly."""
    data = load_routes(catalog_dir("models") / "lm_studio_routes.json").model_dump(mode="json")
    data["providers"] = {key: {"adapter": "lm_studio", "url": url, "local": local}}
    for model in data["models"].values():
        model["provider"] = key

    if good:
        assert RoutesFile.model_validate(data).providers[key].local is local
    else:
        with pytest.raises(ValidationError):
            RoutesFile.model_validate(data)


def test_more_calls_for_a_while_let_an_owner_go_on_until_the_end_date(app, context, fake):
    """Sprint 14 (D110): the bonus counts up to its last day; the next day it is gone."""
    from datetime import timedelta

    from app.models.company import Membership
    from app.models.credits import Wallet
    from app.services.work import owner_limits

    owner = db.session.scalar(
        select(Membership.user_id).where(
            Membership.company_id == context.company_id, Membership.role == "owner"
        )
    )
    wallet = Wallet(
        user_id=owner, calls_a_day=2, calls_bonus=1, calls_bonus_until=owner_limits.today()
    )
    db.session.add(wallet)
    db.session.commit()
    fake(lambda request, route: "Hello.")
    for _ in range(3):  # 2 and 1 more for today
        gateway.complete(ASK, context)
    with pytest.raises(WaitUntil, match="Your limit of 3 AI calls per day"):
        gateway.complete(ASK, context)

    wallet.calls_bonus_until = owner_limits.today() - timedelta(days=1)
    db.session.commit()
    with pytest.raises(WaitUntil, match="Your limit of 2 AI calls per day"):
        gateway.complete(ASK, context)
