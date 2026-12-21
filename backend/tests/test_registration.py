"""An owner makes their own login, only while the admin has opened registration."""

from sqlalchemy import select

from app.extensions import db
from app.models.admin import AppSetting
from app.models.auth import User
from app.services.accounts import owner_logins
from conftest import login


def open_it(app, on=True):
    with app.app_context():
        db.session.add(AppSetting(key="registration_open", value=on))
        db.session.commit()


def post(client, email="new@example.com", password="a-good-password-77"):
    return client.post("/api/v1/register", json={"email": email, "password": password})


def test_closed_by_default_and_nothing_is_made(app, clean_db):
    client = app.test_client()
    assert client.get("/api/v1/register/open").get_json() == {"open": False}
    assert post(client).status_code == 404
    with app.app_context():
        assert db.session.scalar(select(User).where(User.email == "new@example.com")) is None


def test_open_makes_an_owner_login_that_can_log_in(app, clean_db):
    open_it(app)
    client = app.test_client()
    assert client.get("/api/v1/register/open").get_json() == {"open": True}
    assert post(client).status_code == 200
    with app.app_context():
        user = db.session.scalar(select(User).where(User.email == "new@example.com"))
        assert owner_logins.is_owner_login(user.id)
    login(client, "new@example.com", "a-good-password-77")
    assert client.get("/api/v1/me").status_code == 200


def test_a_weak_password_or_a_used_email_is_refused(app, clean_db):
    open_it(app)
    client = app.test_client()
    assert post(client, password="short").status_code in (400, 422)
    assert post(client).status_code == 200
    assert post(app.test_client()).status_code == 409


# --- A limit for making logins (sprint 22) -----------------------------------------------------


def post_from(client, address, number):
    return client.post(
        "/api/v1/register",
        json={"email": f"new{number}@example.com", "password": "a-good-password-77"},
        environ_base={"REMOTE_ADDR": address},
    )


def test_the_sixth_login_from_one_address_in_an_hour_is_refused(app, clean_db):
    from app.core.redis import get_redis

    open_it(app)
    client = app.test_client()
    for number in range(5):
        assert post_from(client, "10.0.0.1", number).status_code == 200
    refused = post_from(client, "10.0.0.1", 5)
    assert refused.status_code == 429
    assert refused.get_json()["error"]["code"] == "too_many_logins"
    assert post_from(client, "10.0.0.2", 6).status_code == 200
    with app.app_context():
        # The count ends by itself after the window
        assert 0 < get_redis().ttl("bos:login:register:ip:10.0.0.1") <= 3600


def test_a_login_that_was_not_made_does_not_count(app, clean_db):
    open_it(app)
    client = app.test_client()
    for _ in range(8):
        response = client.post(
            "/api/v1/register", json={"email": "weak@example.com", "password": "short"}
        )
        assert response.status_code in (400, 422)


def test_there_is_a_limit_for_the_whole_app_in_a_day(app, clean_db):
    from app.core.redis import get_redis

    open_it(app)
    with app.app_context():
        get_redis().set("bos:login:register:day", 50, ex=100)
    assert post_from(app.test_client(), "10.0.0.3", 1).status_code == 429
