"""S1-07: GET /api/v1/health reports PostgreSQL and Redis."""

import fakeredis
from redis.exceptions import ConnectionError as RedisConnectionError
from sqlalchemy.exc import OperationalError

from app.extensions import db


class DownRedis:
    def ping(self):
        raise RedisConnectionError("Connection refused")


def test_health_is_ok_when_both_services_answer(app, client, monkeypatch):
    monkeypatch.setitem(app.extensions, "redis", fakeredis.FakeRedis())

    response = client.get("/api/v1/health")

    assert response.status_code == 200
    assert response.get_json() == {
        "status": "ok",
        "database": "ok",
        "redis": "ok",
        "worker": "late",
    }


def test_health_reports_redis_down(app, client, monkeypatch):
    monkeypatch.setitem(app.extensions, "redis", DownRedis())

    response = client.get("/api/v1/health")

    assert response.status_code == 503
    assert response.get_json() == {
        "status": "degraded",
        "database": "ok",
        "redis": "down",
        "worker": "late",
    }


def test_health_reports_the_database_down(app, client, monkeypatch):
    monkeypatch.setitem(app.extensions, "redis", fakeredis.FakeRedis())

    def broken_execute(*args, **kwargs):
        raise OperationalError("SELECT 1", {}, Exception("server closed the connection"))

    monkeypatch.setattr(db.session, "execute", broken_execute)

    response = client.get("/api/v1/health")

    assert response.status_code == 503
    assert response.get_json()["database"] == "down"


def test_health_needs_no_login(app, client, monkeypatch):
    monkeypatch.setitem(app.extensions, "redis", fakeredis.FakeRedis())

    assert client.get("/api/v1/health").status_code == 200
