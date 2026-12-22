"""S19-02, S19-07: the chat's routes. Another company and a foreign room are not found."""

from sqlalchemy import select

from app.core import live
from app.extensions import db
from app.models.chat import ChatMessage
from conftest import csrf_headers, login, make_company, make_staff, make_user


def call(client, company_id, method, path, body=None):
    response = client.open(
        f"/api/v1/companies/{company_id}/chat{path}",
        method=method,
        json=body,
        headers=csrf_headers(client),
    )
    return response.status_code, response.get_json(silent=True)


def test_the_owner_reads_and_writes_and_staff_sees_the_company_room(app, client, owner_id):
    company_id = make_company(app, owner_id)
    make_staff(app, company_id, "staff@example.com")
    login(client)

    status, body = call(client, company_id, "GET", "/rooms")
    assert status == 200 and body["rooms"][0]["kind"] == "company"
    room_id = body["rooms"][0]["id"]

    status, sent = call(client, company_id, "POST", f"/rooms/{room_id}/messages", {"text": "Hi"})
    assert status == 200 and sent["mine"] and sent["text"] == "Hi"
    status, page = call(client, company_id, "GET", f"/rooms/{room_id}/messages")
    assert [each["text"] for each in page["messages"]] == ["Hi"]
    assert call(client, company_id, "POST", f"/rooms/{room_id}/messages", {"text": " "})[0] in (
        400,
        422,
    )
    assert (
        call(client, company_id, "POST", f"/rooms/{room_id}/read", {"seq": sent["seq"]})[0] == 204
    )

    client.post("/api/v1/auth/logout", headers=csrf_headers(client))
    login(client, "staff@example.com")
    status, page = call(client, company_id, "GET", f"/rooms/{room_id}/messages")
    assert status == 200 and page["room"]["unread"] == 1
    assert (
        call(client, company_id, "POST", f"/rooms/{room_id}/messages", {"text": "Hello"})[0] == 200
    )


def test_another_company_and_an_unknown_room_are_not_found(app, client, owner_id):
    mine = make_company(app, owner_id)
    stranger = make_user(app, "other@example.com")
    theirs = make_company(app, stranger, name="Other")
    login(client)

    _, rooms = call(client, theirs, "GET", "/rooms")
    assert call(client, theirs, "GET", "/rooms")[0] == 404
    assert rooms is None or "rooms" not in rooms
    assert (
        call(client, mine, "GET", "/rooms/00000000-0000-0000-0000-000000000000/messages")[0] == 404
    )


def test_a_new_message_is_announced_to_open_pages(app, owner_id, monkeypatch):
    told = []
    monkeypatch.setattr(live, "_publish", lambda channel, message: told.append(message))
    company_id = make_company(app, owner_id)
    with app.app_context():
        from app.core.history import Actor
        from app.services.talk import chat

        room = chat.company_room(company_id)
        from app.core.transaction import transaction

        with transaction():
            chat.write(company_id, owner_id, room.id, "Hi all", actor=Actor.system())
        assert db.session.scalars(select(ChatMessage)).all()
    assert {"what": ["chat"]} in told
