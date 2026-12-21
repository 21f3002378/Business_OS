"""S6-16: open pages hear that something changed, and nothing else."""

import json

import fakeredis
import pytest
from redis.exceptions import ConnectionError as RedisConnectionError

from app.core import live
from app.core.history import emit_event
from app.core.live import Stream, end_streams_of
from app.core.transaction import transaction
from app.extensions import db
from app.models.company import Membership
from conftest import csrf_headers, login, make_company, make_user

API = "/api/v1"


class DownRedis:
    def __init__(self) -> None:
        self.asked = 0

    def publish(self, *args):
        self.asked += 1
        raise RedisConnectionError("no server")

    def pubsub(self, **options):
        raise RedisConnectionError("no server")


@pytest.fixture
def redis(app, monkeypatch):
    client = fakeredis.FakeRedis()
    monkeypatch.setitem(app.extensions, "redis", client)
    app.extensions.pop("businessos_live", None)
    return client


@pytest.fixture
def quick(monkeypatch):
    """A quiet stream says so at once."""
    monkeypatch.setattr(live, "PING_SECONDS", 0.05)


def heard(text: str) -> tuple[str, dict]:
    name, data = text.strip().split("\n")
    return name.removeprefix("event: "), json.loads(data.removeprefix("data: "))


def told(messages) -> list[tuple[str, dict]]:
    """Everything until the stream ends, without the signs of life in between."""
    return [each for each in map(heard, messages) if each[0] != "ping"]


def next_change(messages) -> dict:
    """On a busy computer some signs of life may come first."""
    return next(data for name, data in map(heard, messages) if name == "changed")


def listen(company_id, user_id=1, may_still_look=lambda: True):
    messages = iter(Stream(company_id, user_id, may_still_look))
    assert next(messages) == "retry: 3000\n\n"
    # Whatever was missed before this connection
    assert heard(next(messages)) == ("changed", {"what": []})
    return messages


def change(company_id, *types):
    with transaction():
        for event_type in types:
            emit_event(company_id, event_type)


def test_a_saved_change_is_told_once_however_many_events_it_has(company_id, redis, quick):
    messages = listen(company_id)
    change(company_id, "task.done", "approval.asked", "task.started")

    assert next_change(messages) == {"what": ["approval", "task"]}
    assert heard(next(messages)) == ("ping", {})


def test_a_change_that_is_not_saved_is_not_told(company_id, redis, quick):
    messages = listen(company_id)
    with pytest.raises(ValueError), transaction():
        emit_event(company_id, "task.done")
        raise ValueError("stop")

    assert heard(next(messages)) == ("ping", {})


def test_no_other_company_is_heard(app, company_id, owner_id, redis, quick):
    other = make_company(app, owner_id, name="Other")
    messages = listen(company_id)
    change(other, "task.done")

    assert heard(next(messages)) == ("ping", {})


def test_the_stream_ends_at_logout_and_when_the_user_may_not_look_any_more(
    company_id, redis, quick, monkeypatch
):
    messages = listen(company_id, user_id=7)
    end_streams_of(8)
    assert heard(next(messages)) == ("ping", {})
    end_streams_of(7)
    assert told(messages) == []

    monkeypatch.setattr(live, "CHECK_SECONDS", 0)
    assert list(listen(company_id, may_still_look=lambda: False)) == []


def test_the_stream_does_not_stay_open_for_ever(company_id, redis, quick, monkeypatch):
    messages = listen(company_id)
    assert heard(next(messages)) == ("ping", {})
    monkeypatch.setattr(live, "LONGEST_SECONDS", 0)
    assert list(messages) == []


def test_without_redis_the_change_is_saved_and_redis_is_left_alone_for_a_while(
    app, company_id, monkeypatch
):
    down = DownRedis()
    monkeypatch.setitem(app.extensions, "redis", down)
    app.extensions.pop("businessos_live", None)

    for _ in range(3):
        change(company_id, "task.done")

    assert down.asked == 1
    app.extensions.pop("businessos_live", None)


def test_the_route_streams_and_says_when_it_cannot(app, client, owner_id, redis, monkeypatch):
    company_id = make_company(app, owner_id)
    login(client)
    response = client.get(f"{API}/companies/{company_id}/stream", buffered=False)

    assert (response.status_code, response.mimetype) == (200, "text/event-stream")
    assert response.headers["X-Accel-Buffering"] == "no"
    parts = response.iter_encoded()
    assert next(parts) == b"retry: 3000\n\n"
    assert b"event: changed" in next(parts)
    assert redis.pubsub_numsub(f"businessos:company:{company_id}")[0][1] == 1
    response.close()
    assert redis.pubsub_numsub(f"businessos:company:{company_id}")[0][1] == 0

    monkeypatch.setitem(app.extensions, "redis", DownRedis())
    response = client.get(f"{API}/companies/{company_id}/stream")
    assert response.status_code == 503
    assert response.get_json()["error"]["code"] == "no_live_updates"


def test_logging_out_ends_the_streams_of_this_user(app, client, owner_id, redis, monkeypatch):
    company_id = make_company(app, owner_id)
    ended = []
    monkeypatch.setattr("app.core.security.auth.end_streams_of", ended.append)
    login(client)
    assert client.get(f"{API}/companies/{company_id}/stream").status_code == 200
    client.post(f"{API}/auth/logout", headers=csrf_headers(client))
    assert ended == [owner_id]


def test_who_left_the_company_or_lost_the_login_may_not_look(app, ctx, owner_id):
    from app.api.live import _may_look

    company_id = make_company(app, owner_id)
    other = make_user(app, "other@example.com")
    assert _may_look(company_id, owner_id)
    assert not _may_look(company_id, other)
    db.session.query(Membership).filter_by(user_id=owner_id).update({"user_id": other})
    db.session.commit()
    assert not _may_look(company_id, owner_id)
