"""An owner makes their own login, only while the admin has opened registration."""

from sqlalchemy import select

from app.extensions import db
from app.models.admin import AppSetting
from app.models.auth import User
from app.services import owner_logins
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
