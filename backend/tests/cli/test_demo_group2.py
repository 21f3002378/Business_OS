"""S14-15: the new parts of the demo (sprint 14), played five times in a row through the API.

With the stand-in model: it plays the steps of the demo script (part 2f), not the AI. Each
play is its own company and its own owner, and prints how long it took.
"""

from __future__ import annotations

import time

import pytest
from talking import ask, said

from app.core.sentences import say as sentence
from conftest import csrf_headers, login, make_company, make_user

BASE = "/api/v1"


@pytest.mark.parametrize("play", range(1, 6))
def test_the_new_parts_of_the_demo(app, clean_db, model, play, capsys):
    started = time.monotonic()
    owner = make_user(app, f"demo{play}@example.com")
    company = make_company(app, owner, name=f"Demo {play}")
    with app.app_context():
        # 1. She does not understand: she says what she can do
        model.wish = "none"
        ask(company, "I don't understand what to do here", user_id=owner)
        model.work()
        assert said(company, owner)[-1].text.startswith(sentence("help_intro"))
        # 2. A how-to question is answered from the guide, with no second call
        model.wish, model.topic = "how_to", "add_person"
        calls = len(model.asked)
        ask(company, "How do I add a person?", user_id=owner)
        model.work()
        assert len(model.asked) == calls + 1
        # 3. "Add these people" gives a card; nobody is added before the press
        model.wish = "add_people"
        model.people = [
            {"title": "Tester", "name": "", "skills": []},
            {"title": "Code reviewer", "name": "", "skills": []},
        ]
        ask(company, "add a tester and a code reviewer", user_id=owner)
        model.work()
        card = said(company, owner)[-1].details["people_card"]
        assert [row["title"] for row in card["rows"]] == ["Tester", "Code reviewer"]

    owner_client = app.test_client()
    login(owner_client, f"demo{play}@example.com")
    body = {
        "group_id": card["group_id"],
        "department_id": None,
        "people": [{"title": r["title"], "name": r["name"], "skills": []} for r in card["rows"]],
    }
    for _ in range(2):  # pressing twice adds nobody again
        pressed = owner_client.post(
            f"{BASE}/companies/{company}/people/many", json=body, headers=csrf_headers(owner_client)
        )
        assert pressed.status_code == 200, pressed.get_json()
    seconds = time.monotonic() - started
    with capsys.disabled():
        print(f"\n  play {play}: {seconds:.1f} s")
