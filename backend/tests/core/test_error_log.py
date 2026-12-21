"""S15-04 and S15-09: what went wrong is listed without any text of a business, and owners can
report a problem."""

import fakeredis
from sqlalchemy import select

from app.extensions import db
from app.models.errors import ErrorNote
from conftest import csrf_headers


def test_an_unexpected_error_is_written_down_without_any_text(app, client, monkeypatch):
    def broken():
        raise RuntimeError("customer Ravi owes 5000")

    monkeypatch.setattr("app.api.health.check_health", broken)
    monkeypatch.setitem(app.config, "PROPAGATE_EXCEPTIONS", False)
    answer = client.get("/api/v1/health")

    assert answer.status_code == 500
    assert "Ravi" not in answer.get_data(as_text=True)
    with app.app_context():
        row = db.session.scalar(select(ErrorNote))
        assert (row.kind, row.status, row.route) == ("server", 500, "/api/v1/health")
        assert row.request_id
        assert "Ravi" not in str((row.route, row.words, row.page, row.browser))


def test_an_owner_reports_a_problem(app, owner_client):
    answer = owner_client.post(
        "/api/v1/report",
        json={"page": "/work?id=3#top", "words": "The  button\nstays grey."},
        headers=csrf_headers(owner_client) | {"User-Agent": "TestBrowser/1.0"},
    )

    assert answer.status_code == 200
    with app.app_context():
        row = db.session.scalar(select(ErrorNote))
        assert (row.kind, row.page, row.words, row.browser) == (
            "report",
            "/work",
            "The button stays grey.",
            "TestBrowser/1.0",
        )
        assert row.user_id is not None


def test_a_report_needs_words_and_a_login_and_has_a_limit(app, owner_client, client):
    headers = csrf_headers(owner_client)
    empty = owner_client.post("/api/v1/report", json={"page": "/", "words": "  "}, headers=headers)
    assert empty.status_code == 422
    for _ in range(10):
        assert (
            owner_client.post(
                "/api/v1/report", json={"page": "/", "words": "x"}, headers=headers
            ).status_code
            == 200
        )
    eleventh = owner_client.post(
        "/api/v1/report", json={"page": "/", "words": "x"}, headers=headers
    )
    assert (eleventh.status_code, eleventh.get_json()["error"]["code"]) == (429, "too_many_reports")
    assert client.post("/api/v1/report", json={"page": "/", "words": "x"}).status_code in (400, 401)


def test_health_says_whether_the_worker_ticked(app, client, monkeypatch):
    import time

    redis = fakeredis.FakeRedis()
    monkeypatch.setitem(app.extensions, "redis", redis)
    assert client.get("/api/v1/health").get_json()["worker"] == "late"
    redis.set("bos:tick", str(time.time()))
    assert client.get("/api/v1/health").get_json()["worker"] == "ok"
    redis.set("bos:tick", str(time.time() - 600))
    assert client.get("/api/v1/health").get_json()["worker"] == "late"
