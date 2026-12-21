"""S14-09: wrong passwords lock a login, easy passwords are refused, a login lasts 14 days."""

import pytest

from app.core.errors import ValidationFailedError
from app.core.security import login_guard, passwords
from app.services.accounts.users import create_user
from conftest import OWNER_EMAIL, PASSWORD

LOGIN = "/api/v1/auth/login"


def wrong(client, email=OWNER_EMAIL):
    return client.post(LOGIN, json={"email": email, "password": "not-the-password"})


def test_five_wrong_passwords_lock_the_login_even_for_the_right_one(client, owner_id):
    for _ in range(login_guard.MOST_WRONG_FOR_EMAIL):
        assert wrong(client).status_code == 400
    locked = client.post(LOGIN, json={"email": OWNER_EMAIL, "password": PASSWORD})

    assert locked.status_code == 429
    assert locked.get_json()["error"]["code"] == "login_locked"
    assert client.get("/api/v1/me").status_code == 401


def test_an_unknown_email_is_locked_in_the_same_way(client, owner_id):
    codes = [wrong(client, "nobody@example.com").status_code for _ in range(7)]

    assert codes == [400] * 5 + [429] * 2


def test_the_lock_is_for_one_email_not_for_everybody(client, owner_id):
    for _ in range(5):
        wrong(client)

    assert wrong(client, "someone.else@example.com").status_code == 400


def test_a_right_password_clears_the_count(client, owner_id):
    for _ in range(4):
        wrong(client)
    assert client.post(LOGIN, json={"email": OWNER_EMAIL, "password": PASSWORD}).status_code == 200
    client.post("/api/v1/auth/logout")
    for _ in range(4):
        assert wrong(client).status_code == 400


def test_twenty_wrong_from_one_address_lock_every_email(client, owner_id):
    for number in range(login_guard.MOST_WRONG_FOR_ADDRESS):
        wrong(client, f"person{number}@example.com")

    answer = client.post(LOGIN, json={"email": OWNER_EMAIL, "password": PASSWORD})
    assert answer.status_code == 429


def test_the_lock_ends_after_a_quarter_of_an_hour(app, client, owner_id):
    for _ in range(5):
        wrong(client)
    redis = app.extensions["redis"]
    for key in redis.keys("bos:login:*"):
        assert 0 < redis.ttl(key) <= login_guard.WINDOW_SECONDS
        redis.delete(key)

    assert client.post(LOGIN, json={"email": OWNER_EMAIL, "password": PASSWORD}).status_code == 200


def test_redis_holds_no_plain_email(app, client, owner_id):
    wrong(client)

    assert all(OWNER_EMAIL.encode() not in key for key in app.extensions["redis"].keys("*"))


def test_a_login_lasts_fourteen_days_without_use(app, client, owner_id):
    response = client.post(LOGIN, json={"email": OWNER_EMAIL, "password": PASSWORD})

    assert app.config["PERMANENT_SESSION_LIFETIME"].days == 14
    cookie = next(c for c in response.headers.getlist("Set-Cookie") if c.startswith("session="))
    assert "Expires=" in cookie


@pytest.mark.parametrize(
    "password",
    ["password123", "Password1234", "qwertyuiop12", "1234567890", "aaaaaaaaaaaa", "owner.test.99"],
)
def test_easy_passwords_are_refused(ctx, password):
    with pytest.raises(ValidationFailedError):
        create_user("owner.test@example.com", password)


def test_a_short_password_is_refused(ctx):
    with pytest.raises(ValidationFailedError):
        create_user("new.person@example.com", "Short9x!")


def test_a_good_password_is_taken(ctx):
    assert create_user("new.person@example.com", "tulip-lantern-river-42").id


def test_the_check_alone():
    assert passwords.is_too_easy("Welcome2027!")
    assert not passwords.is_too_easy("tulip-lantern-river-42")
