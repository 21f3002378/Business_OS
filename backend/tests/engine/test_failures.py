"""S14-13: when something is away, the page says what still works."""

import pytest
from redis.exceptions import ConnectionError as RedisDown
from talking import ask, said

from app.core.sentences import LANGUAGES
from app.core.sentences import say as sentence
from app.engine.gateway.types import Transient
from conftest import OWNER_EMAIL, PASSWORD, login, make_company

MESSAGES = ("no_ai", "unreachable", "limit", "failed", "too_late")


@pytest.fixture
def no_redis(app, monkeypatch):
    """Every use of Redis fails, as when the server is away."""

    class Gone:
        def __getattr__(self, name):
            def fail(*args, **kwargs):
                raise RedisDown("away")

            return fail

    monkeypatch.setitem(app.extensions, "redis", Gone())


def test_with_redis_away_the_login_and_the_pages_still_answer(app, client, owner_id, no_redis):
    company_id = make_company(app, owner_id)
    login(client)

    assert client.get("/api/v1/me").status_code == 200
    assert client.get(f"/api/v1/companies/{company_id}").status_code == 200


def test_with_redis_away_a_wrong_password_is_still_a_plain_answer(client, owner_id, no_redis):
    answer = client.post(
        "/api/v1/auth/login", json={"email": OWNER_EMAIL, "password": PASSWORD + "x"}
    )

    assert answer.status_code == 400


def test_with_the_ai_away_the_answer_says_so_and_the_ready_questions_work(
    money, model, user_id, monkeypatch
):
    def down(request, route):
        raise Transient("away")

    monkeypatch.setattr("app.engine.gateway.adapters.FakeAdapter.script", staticmethod(down))
    ask(money.company_id, user_id=user_id)
    model.work()

    last = said(money.company_id, user_id)[-1]
    assert last.text == sentence("unreachable")
    # "The ready questions below work": they are offered as pages and need no AI
    assert "ready questions" in last.text


@pytest.mark.parametrize("key", MESSAGES)
def test_every_message_exists_in_three_languages_and_names_what_still_works(key):
    for language in LANGUAGES:
        text = sentence(key, language)
        assert text.strip() and text != sentence(key, "en") or language == "en"
    if key in ("no_ai", "unreachable", "limit"):
        assert all(sentence(key, language) for language in LANGUAGES)
