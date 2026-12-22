"""S44-14: the sample studio has a made-up past of finished jobs, with payments, rounds and the
hours of the work, written through the real services and without a model; and Tara joins the
sample once her exam is passed."""

from collections import Counter
from contextlib import contextmanager
from datetime import timedelta

from sqlalchemy import select

from app.cli.demo import demo_fresh_command, stand_in
from app.engine.tools.analysis.datasets import read_dataset
from app.extensions import db
from app.models.company import Company, Membership
from app.models.org import Member
from app.packs.client_work.models import Delivery
from app.scenarios import client_orders
from app.services.company.companies import today_in

STUDIO = "Frame Forward Studio (sample)"


def _studio(owner_id: int) -> Company:
    db.session.expire_all()
    return db.session.scalars(
        select(Company)
        .join(Membership, Membership.company_id == Company.id)
        .where(
            Membership.user_id == owner_id,
            Company.name == STUDIO,
            Company.archived_at.is_(None),
        )
    ).one()


def test_studio_sample_has_a_past_with_payments_rounds_and_hours(app, owner_id):
    from conftest import OWNER_EMAIL as EMAIL

    with app.app_context():
        made = app.test_cli_runner().invoke(demo_fresh_command, [EMAIL, "--template", "studio"])
        assert made.exit_code == 0, made.output
        company = _studio(owner_id)
        past = client_orders.read("studio")["past"]["jobs"]
        yesterday = today_in(company) - timedelta(days=1)

        jobs = read_dataset(company.id, "jobs", last=yesterday)
        assert len(jobs) == len(past) >= 15
        assert int(jobs["hours"].isna().sum()) == 2
        assert set(jobs["rounds"]) <= {1, 2, 3} and set(jobs["rounds"]) == {1, 2, 3}
        assert jobs["days"].notna().all()
        assert max(Counter(jobs["client"]).values()) >= 2

        # The services earn clearly different amounts an hour; one well below the average
        timed = jobs[jobs["hours"].notna()]
        per_service = timed.groupby("service")[["amount", "hours"]].sum()
        an_hour = per_service["amount"] / per_service["hours"]
        average = timed["amount"].sum() / timed["hours"].sum()
        assert len(an_hour) == 3 and an_hour.min() < 0.85 * average < average < an_hour.max()

        orders = read_dataset(company.id, "orders", last=yesterday)
        assert len(orders) == len(past)
        assert orders["delivered"].notna().all()
        paid = int(orders["paid"].notna().sum())
        assert 0 < paid < len(orders)
        money = read_dataset(company.id, "money", last=yesterday)
        assert (money["direction"] == "in").sum() >= paid

        # Nothing of the past waits for anybody: no delivery waits for an answer
        states = db.session.scalars(
            select(Delivery.state).where(
                Delivery.company_id == company.id, Delivery.sent_on <= yesterday
            )
        ).all()
        assert states and set(states) <= {"ok", "changes"}


def test_sample_past_makes_no_model_call(app, ctx, owner_id, monkeypatch):
    calls: list[str] = []
    in_the_past: list[int] = []

    @contextmanager
    def counting(answer):
        def counted(request, route):
            calls.append(request.tier)
            return answer(request, route)

        with stand_in(counted):
            yield

    real = client_orders.OrdersSample._write_past

    def write_past(self, past):
        before = len(calls)
        real(self, past)
        in_the_past.append(len(calls) - before)

    monkeypatch.setattr(client_orders.OrdersSample, "_write_past", write_past)
    sample = client_orders.OrdersSample(owner_id, client_orders.read("studio"), counting)
    sample.make()
    # The past was written, without one model call; today's orders still asked the stand-in
    assert in_the_past == [0]
    assert calls


def test_tara_joins_the_sample_only_once_her_exam_is_passed(app, ctx, owner_id, monkeypatch):
    from analysis_data import tara_passes_her_exam

    from app.cli.demo import make_orders_sample

    def analysts(company):
        return db.session.scalars(
            select(Member).where(Member.company_id == company.id, Member.title == "Analyst")
        ).all()

    from app.engine.abilities import scores

    real = scores.read_scores

    def not_tested():
        found = real()
        found["posts"].pop("analyst", None)
        return found

    # Not tested yet: the post stays empty, and nobody is made up for it
    with monkeypatch.context() as patch:
        patch.setattr(scores, "read_scores", not_tested)
        assert analysts(make_orders_sample(owner_id, "studio")) == []
    tara_passes_her_exam(monkeypatch)
    [tara] = analysts(make_orders_sample(owner_id, "studio"))
    assert tara.kind == "ai"
