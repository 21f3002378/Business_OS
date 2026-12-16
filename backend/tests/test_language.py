"""S20-02: each login chooses English or Hindi for the daily pages."""

from conftest import csrf_headers, login, make_user


def test_a_login_chooses_its_language_and_it_stays(app, client, owner_id):
    login(client)
    assert client.get("/api/v1/me").get_json()["user"]["language"] == "en"

    response = client.put(
        "/api/v1/me/language", json={"language": "hi"}, headers=csrf_headers(client)
    )
    assert response.status_code == 200 and response.get_json()["language"] == "hi"
    assert client.get("/api/v1/me").get_json()["user"]["language"] == "hi"


def test_only_english_and_hindi_and_only_for_oneself(app, client, owner_id):
    other = make_user(app, "other@example.com")
    login(client)

    bad = client.put("/api/v1/me/language", json={"language": "fr"}, headers=csrf_headers(client))
    assert bad.status_code in (400, 422)
    extra = client.put(
        "/api/v1/me/language",
        json={"language": "hi", "user_id": other},
        headers=csrf_headers(client),
    )
    assert extra.status_code in (400, 422)
