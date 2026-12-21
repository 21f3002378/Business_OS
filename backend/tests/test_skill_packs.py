"""S17-05: skill packs for people come from files only."""

from app.services.company.people import MOST_SKILLS
from app.services.company.skill_packs import load_packs, packs_for
from conftest import login


def test_every_pack_loads_and_holds_at_most_eight_words(app, ctx):
    packs = load_packs()
    assert len(packs) >= 12
    assert all(1 <= len(pack.words) <= MOST_SKILLS for pack in packs)


def test_a_backend_developer_gets_python_and_java(app, ctx):
    keys = [pack.key for pack in packs_for("Backend developer")]
    assert {"python_backend", "java_backend"} <= set(keys)
    assert "tailoring" not in keys


def test_the_page_answers_a_login_only(app, client, owner_id):
    assert client.get("/api/v1/skill-packs").status_code == 401
    login(client)
    found = client.get("/api/v1/skill-packs?title=tester").get_json()
    assert [pack["key"] for pack in found["packs"]] == ["testing"]
