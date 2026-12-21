"""S1-03: JSON login with a session cookie, CSRF on writes, tokens for scripts."""

from conftest import OWNER_EMAIL, PASSWORD, csrf_headers, login, token_headers

NEW_COMPANY = {"name": "Diya Candles", "template_key": "product_maker"}


def test_login_starts_a_session_and_sets_the_csrf_cookie(client, owner_id):
    response = client.post("/api/v1/auth/login", json={"email": OWNER_EMAIL, "password": PASSWORD})

    assert response.status_code == 200
    body = response.get_json()
    assert body["user"] == {"id": owner_id, "email": OWNER_EMAIL}
    cookies = response.headers.getlist("Set-Cookie")
    session_cookie = next(c for c in cookies if c.startswith("session="))
    assert "HttpOnly" in session_cookie
    assert "SameSite=Lax" in session_cookie
    xsrf_cookie = next(c for c in cookies if c.startswith("XSRF-TOKEN="))
    assert "HttpOnly" not in xsrf_cookie  # the Vue app must be able to read it
    assert client.get("/api/v1/me").status_code == 200


def test_wrong_password_is_refused_in_plain_words(client, owner_id):
    response = client.post(
        "/api/v1/auth/login", json={"email": OWNER_EMAIL, "password": "not-the-password"}
    )

    assert response.status_code == 400
    error = response.get_json()["error"]
    assert error["code"] == "login_failed"
    assert error["message"] == "That email and password do not match. Please try again."


def test_unknown_email_gets_the_same_answer_as_a_wrong_password(client, owner_id):
    response = client.post(
        "/api/v1/auth/login", json={"email": "nobody@example.com", "password": PASSWORD}
    )

    assert response.status_code == 400
    assert response.get_json()["error"]["code"] == "login_failed"


def test_api_without_login_answers_json_401_never_a_redirect(client):
    response = client.get("/api/v1/me", headers={"Accept": "text/html"})

    assert response.status_code == 401
    assert "Location" not in response.headers
    assert response.get_json() == {
        "error": {"code": "unauthenticated", "message": "Please log in to continue."}
    }


def test_a_write_without_the_csrf_header_is_refused(owner_client):
    response = owner_client.post("/api/v1/companies", json=NEW_COMPANY)

    assert response.status_code == 400
    assert response.get_json()["error"]["code"] == "csrf_failed"
    assert owner_client.get("/api/v1/me").get_json()["memberships"] == []


def test_a_write_with_a_wrong_csrf_header_is_refused(owner_client):
    response = owner_client.post(
        "/api/v1/companies", json=NEW_COMPANY, headers={"X-XSRF-Token": "forged"}
    )

    assert response.status_code == 400
    assert response.get_json()["error"]["code"] == "csrf_failed"


def test_a_write_with_the_csrf_header_succeeds(owner_client):
    response = owner_client.post(
        "/api/v1/companies", json=NEW_COMPANY, headers=csrf_headers(owner_client)
    )

    assert response.status_code == 201


def test_scripts_use_an_auth_token_without_csrf(app, client, owner_id):
    response = client.post("/api/v1/companies", json=NEW_COMPANY, headers=token_headers(app))

    assert response.status_code == 201


def test_login_returns_an_auth_token_when_asked(client, owner_id):
    response = client.post(
        "/api/v1/auth/login?include_auth_token",
        json={"email": OWNER_EMAIL, "password": PASSWORD},
    )
    token = response.get_json()["user"]["authentication_token"]

    fresh_client = client.application.test_client()
    me = fresh_client.get("/api/v1/me", headers={"Authentication-Token": token})
    assert me.status_code == 200


def test_an_invalid_token_is_refused(client, owner_id):
    response = client.get("/api/v1/me", headers={"Authentication-Token": "invalid"})

    assert response.status_code == 401


def test_logout_ends_the_session(client, owner_id):
    login(client)

    response = client.post("/api/v1/auth/logout", headers=csrf_headers(client))

    assert response.status_code == 200
    assert client.get("/api/v1/me").status_code == 401
