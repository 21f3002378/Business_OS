"""Test setup: a real PostgreSQL test database, built by the Alembic migrations.

Settings come from the repository's .env locally and from the workflow in CI;
TEST_DATABASE_URL must point at a database that tests may wipe. With ``pytest -n 3`` the
tests run side by side: each worker has tables of its own, in its own schema of that database.
"""

from __future__ import annotations

import os
import uuid
from collections.abc import Iterator
from pathlib import Path

import fakeredis
import pytest
from dotenv import load_dotenv
from flask import Flask
from flask.testing import FlaskClient
from flask_migrate import upgrade
from sqlalchemy import select, text

REPO_DIR = Path(__file__).resolve().parents[2]
load_dotenv(REPO_DIR / ".env")  # real environment variables win

from studio import Studio  # noqa: E402

from app import create_app  # noqa: E402
from app.core import jobs  # noqa: E402
from app.core.history import Actor  # noqa: E402
from app.extensions import db  # noqa: E402
from app.models.company import Membership  # noqa: E402
from app.packs.inventory.orders import Line  # noqa: E402
from app.packs.inventory.sales import create_sales_order, deliver_sales_order  # noqa: E402
from app.services.accounts.users import create_user, get_user_by_email  # noqa: E402
from app.services.company.companies import create_company  # noqa: E402
from app.services.records import ledger  # noqa: E402
from crew import Crew  # noqa: E402
from shop import DAY, USER, Shop, build_shop  # noqa: E402

PASSWORD = "correct-horse-battery"
OWNER_EMAIL = "owner@example.com"
# "gw0", "gw1", ... when the tests run side by side
WORKER = os.environ.get("PYTEST_XDIST_WORKER")
SCHEMA = f"test_{WORKER}" if WORKER else "public"
# For every app that a test creates and that uses the database
OWN_TABLES = {
    "SQLALCHEMY_ENGINE_OPTIONS": {
        "pool_pre_ping": True,
        "connect_args": {"options": f"-csearch_path={SCHEMA}"},
    }
}


@pytest.fixture(scope="session")
def app() -> Iterator[Flask]:
    # Never serve a locally built frontend in tests; test_web.py builds its own
    app = create_app(
        "testing",
        overrides=OWN_TABLES
        | {
            "FRONTEND_DIST_DIR": str(REPO_DIR / "no-such-dist"),
            # The sample companies make more than 100 stand-in calls; tests that look at
            # the limit set their own
            "LIMIT_CALLS_PER_DAY": 100_000,
        },
    )
    # Nothing that a test changes is told to the developer's open pages
    app.extensions["redis"] = fakeredis.FakeRedis()
    with app.app_context():
        # Start from an empty schema and build it with the migrations, as production does
        db.session.execute(text(f"DROP SCHEMA IF EXISTS {SCHEMA} CASCADE"))
        db.session.execute(text(f"CREATE SCHEMA {SCHEMA}"))
        db.session.commit()
        upgrade()
        db.session.remove()
    yield app


def empty_all_tables() -> None:
    """Children before parents. Much faster than TRUNCATE for a few rows per table."""
    for table in reversed(db.metadata.sorted_tables):
        db.session.execute(table.delete())
    db.session.commit()


@pytest.fixture
def clean_db(app: Flask) -> Iterator[None]:
    """Empty every table after the test."""
    yield
    with app.app_context():
        db.session.remove()
        empty_all_tables()
        db.session.remove()


_real_send = jobs._send


@pytest.fixture
def real_send():
    """The function that ``sent_jobs`` replaces, for the test of the message itself."""
    return _real_send


@pytest.fixture(autouse=True)
def sent_jobs() -> Iterator[list[tuple[uuid.UUID, str]]]:
    """Collects (task id, queue) instead of sending jobs."""
    sent: list[tuple[uuid.UUID, str]] = []
    # Its own patch: sharing the test's one would keep that alive during clean-up
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(jobs, "_send", lambda task_id, queue: sent.append((task_id, queue)))
        yield sent


@pytest.fixture(autouse=True)
def fresh_login_counts(app: Flask) -> Iterator[None]:
    """Wrong passwords of one test must never lock the logins of the next one."""
    redis = app.extensions["redis"]
    for key in redis.keys("bos:login:*"):
        redis.delete(key)
    yield
    for key in redis.keys("bos:login:*"):
        redis.delete(key)


@pytest.fixture
def ctx(app: Flask, clean_db: None) -> Iterator[None]:
    """An app context for calling services directly."""
    with app.app_context():
        yield
        db.session.remove()


@pytest.fixture
def client(app: Flask, clean_db: None) -> FlaskClient:
    return app.test_client()


def make_user(app: Flask, email: str = OWNER_EMAIL, password: str = PASSWORD) -> int:
    with app.app_context():
        user_id = create_user(email, password).id
        db.session.remove()
    return user_id


def make_company(
    app: Flask,
    owner_id: int,
    *,
    name: str = "Test Candles",
    template_key: str = "product_maker",
    is_sample: bool = True,
) -> uuid.UUID:
    with app.app_context():
        company_id = create_company(
            owner_id=owner_id,
            name=name,
            template_key=template_key,
            is_sample=is_sample,
            actor=Actor.system(),
        ).id
        db.session.remove()
    return company_id


def make_staff(app: Flask, company_id: uuid.UUID, email: str = "staff@example.com") -> int:
    """A login that works in the company but does not own it."""
    user_id = make_user(app, email)
    with app.app_context():
        db.session.add(Membership(company_id=company_id, user_id=user_id, role="staff"))
        db.session.commit()
        db.session.remove()
    return user_id


def login(client: FlaskClient, email: str = OWNER_EMAIL, password: str = PASSWORD):
    response = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert response.status_code == 200, response.get_json()
    return response


def csrf_headers(client: FlaskClient) -> dict[str, str]:
    """What the Vue API client sends on every write: the XSRF-TOKEN cookie as a header."""
    cookie = client.get_cookie("XSRF-TOKEN")
    assert cookie is not None, "login should set the XSRF-TOKEN cookie"
    return {"X-XSRF-Token": cookie.value}


def token_headers(app: Flask, email: str = OWNER_EMAIL) -> dict[str, str]:
    """What scripts send instead of a session cookie."""
    with app.app_context():
        token = get_user_by_email(email).get_auth_token()
        db.session.remove()
    return {"Authentication-Token": token}


@pytest.fixture
def owner_id(app: Flask, clean_db: None) -> int:
    return make_user(app)


@pytest.fixture
def owner_client(client: FlaskClient, owner_id: int) -> FlaskClient:
    """A browser session logged in as the owner."""
    login(client)
    return client


@pytest.fixture
def company_id(app: Flask, ctx: None, owner_id: int) -> uuid.UUID:
    """A sample product business, for calling services directly."""
    return make_company(app, owner_id)


@pytest.fixture
def shop(company_id: uuid.UUID) -> Shop:
    """The same company with a tiny candle business in it."""
    return build_shop(company_id)


@pytest.fixture
def studio(app: Flask, ctx: None, owner_id: int, sent_jobs: list, monkeypatch) -> Studio:
    """A business that does projects for clients (decision D66)."""
    company_id = make_company(app, owner_id, name="Banyan Studio", template_key="service_firm")
    return Studio(company_id, sent_jobs, monkeypatch)


@pytest.fixture
def crew(company_id: uuid.UUID, sent_jobs: list[tuple[uuid.UUID, str]]) -> Crew:
    """The same company with an employee who does whatever the test says."""
    return Crew(company_id, sent_jobs)


# --- The talk (sprint 10) -------------------------------------------------------------------
@pytest.fixture
def model(monkeypatch, sent_jobs):
    from talking import Model  # here, because talking.py imports this file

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


@pytest.fixture
def user_id(owner_id) -> int:
    return owner_id


@pytest.fixture
def staff_sees_all(monkeypatch):
    """For the tests of what a staff login may *not read* (amounts): let it see every member's
    work. What it may see by department is tested in test_studio_scope.py."""
    from app.models.org import Member
    from app.services.talk import desk

    def everybody(company_id, user_id):
        return set(db.session.scalars(select(Member.id).where(Member.company_id == company_id)))

    monkeypatch.setattr(desk, "staff_members", everybody)
