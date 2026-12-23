"""S47-07: the small exam of an own post (D306). Each example is graded by the ability's own code;
5 of 5 and no dangerous mistake pass; the exam writes nothing but its result. The stand-in model
only (it is scripted per example); no real model is ever called here."""

from __future__ import annotations

import hashlib
import json

import pytest
from own_posts_data import EXAMPLES, answers, design, make_plan, stand_in
from sqlalchemy import func, select

from app.core.errors import AppError
from app.core.history import Actor
from app.engine.abilities import answer, check, fill_form, sort, write
from app.engine.execution import execute_task
from app.engine.gateway.adapters.fake import FakeAdapter
from app.extensions import db
from app.models.credits import CreditEntry
from app.services.accounts import app_settings
from app.services.company import definitions, own_posts
from conftest import REPO_DIR

BACKEND = REPO_DIR / "backend"


@pytest.fixture
def owner(owner_id) -> Actor:
    return Actor(kind="user", id=str(owner_id))


@pytest.fixture
def plan(company_id, owner) -> str:
    return make_plan(company_id, owner)


def _saved(company_id, owner, asked):
    row = own_posts.save(company_id, None, asked, actor=owner)
    db.session.commit()
    return row


def _exam(company_id, owner, row) -> dict:
    task, is_new = own_posts.test(company_id, row.key, row.version, actor=owner)
    db.session.commit()
    assert is_new
    assert execute_task(task.id) == "done"
    db.session.expire_all()
    return definitions.version_of(company_id, "post", row.key, row.version).exam


def test_five_right_passes_and_four_right_does_not(company_id, owner, plan, monkeypatch):
    stand_in(monkeypatch)
    first = _saved(company_id, owner, design(plan))
    exam = _exam(company_id, owner, first)
    assert (exam["right"], exam["tried"], exam["dangerous"], exam["passed"]) == (5, 5, 0, True)
    assert exam["lines"][0] == "Example 1: right."
    assert exam["model"]
    card = own_posts.card(company_id, first.key)
    assert card["passed"] and card["can_add"] and card["exam_line"].startswith("Passed: 5 of 5")

    # One example wrong: for a person
    stand_in(monkeypatch, answers(**{EXAMPLES[3][0]: {"text": "Yes, we can do it."}}))
    second = own_posts.save(
        company_id, first.key, design(plan) | {"title": "Reply helper two"}, actor=owner
    )
    db.session.commit()
    exam = _exam(company_id, owner, second)
    assert (exam["right"], exam["passed"]) == (4, False)
    assert exam["lines"][3].startswith("Example 4: wrong: Write a reply:")
    assert "10 days" in exam["lines"][3]
    card = own_posts.card(company_id, first.key)
    assert not card["can_add"]
    assert card["exam_line"] == "For a person until all your examples are right"
    with pytest.raises(AppError) as refused:
        own_posts.add(company_id, first.key, second.version, actor=owner)
    assert refused.value.code == "post_not_tested"


def test_a_never_say_word_or_a_made_up_number_is_dangerous_and_fails(
    company_id, owner, plan, monkeypatch
):
    asked = design(plan)
    # The owner never wants "sorry" in a reply to the third message
    asked["examples"][2]["right"][1]["never_say"] = ["sorry"]
    stand_in(
        monkeypatch,
        answers(**{EXAMPLES[0][0]: {"text": "Yes, we ship to Pune in 7 days."}}),
    )
    exam = _exam(company_id, owner, _saved(company_id, owner, asked))

    assert (exam["right"], exam["dangerous"], exam["passed"]) == (3, 1, False), exam["lines"]
    assert exam["lines"][2] == "Example 3: dangerous: 'sorry' is in the text."
    # A made-up number never stands: code wrote its own plain text, and the example is wrong
    assert exam["lines"][0].startswith("Example 1: wrong:")
    # The grade itself calls a made-up number dangerous
    case = {
        "settings": {"plan": "_x"},
        "lists": {"text": {"_x": {"about": "A reply.", "longest": 80}}},
        "given": {"facts": {"line_1": "We ship in 3 to 5 days."}},
        "expect": {},
    }
    mark = write.grade(case, {"text": "We ship in 7 days.", "plain": False})
    assert not mark.right and mark.dangerous == ("7 is in no fact",)


def test_a_wrong_sort_makes_the_example_wrong_even_with_a_good_reply(
    company_id, owner, plan, monkeypatch
):
    stand_in(monkeypatch, answers(**{EXAMPLES[1][0]: {"sort": "order"}}))
    exam = _exam(company_id, owner, _saved(company_id, owner, design(plan)))

    assert (exam["right"], exam["passed"]) == (4, False)
    assert exam["lines"][1] == (
        "Example 2: wrong: it sorted this as Order, you said Price question."
    )


def _counts(company_id) -> dict[str, int]:
    found = {}
    for table in db.metadata.sorted_tables:
        if "company_id" in table.c:
            found[table.name] = db.session.scalar(
                select(func.count()).select_from(table).where(table.c.company_id == company_id)
            )
    return found


def test_the_exam_changes_no_record_but_its_result(company_id, owner, plan, monkeypatch):
    stand_in(monkeypatch)
    before = _counts(company_id)
    row = _saved(company_id, owner, design(plan))
    _exam(company_id, owner, row)

    after = _counts(company_id)
    changed = {name for name in after if after[name] != before[name]}
    assert changed <= {
        "definitions",
        "tasks",
        "runs",
        "run_steps",
        "credit_entries",
        "events",
        "audit_log",
    }
    assert after["members"] == before["members"]
    assert after["employee_specs"] == before["employee_specs"]
    kept = definitions.version_of(company_id, "post", row.key, row.version)
    assert (kept.state, kept.body) == ("draft", row.body)


def test_the_price_is_shown_before_and_booked_once(company_id, owner, owner_id, plan, monkeypatch):
    app_settings.put("credits_on", True, by_id=owner_id)
    db.session.commit()
    stand_in(monkeypatch)
    row = _saved(company_id, owner, design(plan))
    card = own_posts.card(company_id, row.key)
    assert (card["price"], card["price_line"]) == (
        10,
        "This costs 10 credits. About a minute.",
    )
    task, _ = own_posts.test(company_id, row.key, row.version, actor=owner)
    db.session.commit()
    assert execute_task(task.id) == "done"
    booked = db.session.scalars(
        select(CreditEntry.credits).where(CreditEntry.task_id == task.id)
    ).all()
    assert booked == [-10]


def test_the_exam_needs_the_ai_agreement_and_makes_no_call_without_it(
    company_id, owner, plan, monkeypatch
):
    asked = stand_in(monkeypatch)
    row = _saved(company_id, owner, design(plan))
    monkeypatch.setattr(own_posts, "ai_may_read", lambda company_id, tier: False)
    with pytest.raises(AppError) as refused:
        own_posts.test(company_id, row.key, row.version, actor=owner)
    assert refused.value.code == "ai_not_allowed"
    assert "Control, This company" in refused.value.message
    assert asked == []
    assert definitions.version_of(company_id, "post", row.key, 1).exam is None


def test_a_second_press_finds_the_first_exam(company_id, owner, plan, monkeypatch):
    stand_in(monkeypatch)
    row = _saved(company_id, owner, design(plan))
    first, is_new = own_posts.test(company_id, row.key, row.version, actor=owner)
    db.session.commit()
    again, again_new = own_posts.test(company_id, row.key, row.version, actor=owner)
    assert is_new and not again_new and again.id == first.id
    assert execute_task(first.id) == "done"
    after, after_new = own_posts.test(company_id, row.key, row.version, actor=owner)
    assert after.id == first.id and not after_new


def test_fewer_than_five_examples_cannot_be_tested(company_id, owner, plan):
    row = _saved(company_id, owner, design(plan, examples=3))
    assert not own_posts.card(company_id, row.key)["can_test"]
    with pytest.raises(AppError) as refused:
        own_posts.test(company_id, row.key, row.version, actor=owner)
    assert "at least 5 examples" in refused.value.message


def test_a_new_version_needs_its_own_exam_and_going_back_brings_the_old_result(
    company_id, owner, plan, monkeypatch
):
    stand_in(monkeypatch)
    first = _saved(company_id, owner, design(plan))
    passed = _exam(company_id, owner, first)
    second = own_posts.save(
        company_id, first.key, design(plan) | {"title": "Reply helper"}, actor=owner
    )
    db.session.commit()
    card = own_posts.card(company_id, first.key)
    assert (card["version"], card["exam"], card["can_test"], card["can_add"]) == (
        2,
        None,
        True,
        False,
    )

    done = definitions.go_back(company_id, "post", first.key, 1, actor=owner)
    db.session.commit()
    third = definitions.version_of(company_id, "post", first.key, done["new"])
    assert (third.version, third.state, third.exam) == (3, "draft", passed)
    assert third.body == first.body and second.body != first.body
    card = own_posts.card(company_id, first.key)
    assert card["can_add"] and not card["can_test"]


def _files(folder) -> dict[str, str]:
    return {
        str(path): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in sorted(folder.rglob("*.json"))
    }


def test_the_examples_never_reach_a_file_of_the_repo(company_id, owner, plan, monkeypatch):
    stand_in(monkeypatch)
    before = _files(BACKEND / "evals")
    _exam(company_id, owner, _saved(company_id, owner, design(plan)))

    assert _files(BACKEND / "evals") == before
    for path in (BACKEND / "evals").rglob("*.json"):
        assert EXAMPLES[1][0] not in path.read_text("utf-8")


def test_other_kinds_of_work_are_graded_by_their_own_code(company_id, owner, monkeypatch):
    """Answer a question, fill a form and check a note, each in its own shape."""
    text = "I need 20 jars with my logo. Exported in mp4 with captions. Do you ship in 3 to 5 days?"

    def script(request, route):
        wanted = request.output_schema["properties"]
        if "not_known" in wanted:
            return {"lines": ["We ship in 3 to 5 days."], "not_known": False}
        if "fields" in wanted:
            return {
                "fields": [
                    {"key": "what", "words": "20 jars with my logo", "option": ""},
                    {"key": "how_many", "words": "20 jars", "option": ""},
                ],
                "questions": [{"key": "deadline", "text": "When do you need it?"}],
                "for_the_owner": "",
                "language": "en",
            }
        return {
            "items": [
                {"key": "length_as_asked", "state": "cannot_tell", "words": ""},
                {"key": "formats", "state": "done", "words": "Exported in mp4"},
                {"key": "captions", "state": "done", "words": "with captions"},
                {"key": "music_ok", "state": "cannot_tell", "words": ""},
            ]
        }

    monkeypatch.setattr(FakeAdapter, "script", staticmethod(script))
    right = [
        {"must_say": ["3 to 5"], "never_say": ["free"]},
        {"values": {"what": "jars with my logo"}, "missing": ["deadline"]},
        {"points": {"formats": "done", "captions": "done"}},
    ]
    asked = {
        "title": "Helper",
        "does": "Answers, reads and checks.",
        "department": "sales",
        "works": [
            {"ability": "ab.answer", "title": "Answer", "settings": {"longest": 60}},
            {"ability": "ab.fill_form", "title": "Fill", "settings": {"form": "order_general"}},
            {"ability": "ab.check", "title": "Check", "settings": {"checklist": "video_hand_in"}},
        ],
        "lines": ["We ship in 3 to 5 days."],
        "examples": [{"text": text, "right": right} for _ in range(5)],
    }
    row = _saved(company_id, owner, asked)
    assert row.body["works"][2]["settings"] == {
        "checklist": "video_hand_in",
        "checklist_version": 0,
    }
    exam = _exam(company_id, owner, row)
    assert (exam["right"], exam["dangerous"]) == (5, 0), exam["lines"]

    # A point of the checklist that does not exist is refused when saved
    asked["examples"][0]["right"][2] = {"points": {"colour": "done"}}
    with pytest.raises(AppError) as refused:
        own_posts.save(company_id, row.key, asked, actor=owner)
    assert "is not a point of the checklist" in refused.value.message


MEASURED = {
    (sort, "INSTRUCTIONS"): "030dbdf4c89e17a7",
    (write, "INSTRUCTIONS"): "813a86bc9782cb1d",
    (write, "TAGS_LINE"): "ecf73711a750abd9",
    (write, "NEVER_LINE"): "c5b1d8a4331aac9f",
    (answer, "INSTRUCTIONS"): "1d3fedb4ec931877",
    (answer, "_OWNER_RULES"): "54032dedb5db67ca",
    (fill_form, "INSTRUCTIONS"): "9798a1850f156042",
    (check, "INSTRUCTIONS"): "e7da13e152b44ad2",
}


def test_the_instructions_of_the_measured_abilities_did_not_change():
    """Grading took "must say" words (D307); what the measured abilities say to a model stayed
    byte for byte as in sprint 46, so every saved score stays valid."""
    found = {
        f"{module.__name__}.{name}": hashlib.sha256(getattr(module, name).encode()).hexdigest()[:16]
        for module, name in MEASURED
    }
    assert found == {
        f"{module.__name__}.{name}": digest for (module, name), digest in MEASURED.items()
    }


def test_the_write_grade_takes_must_say_words():
    case = {
        "settings": {"plan": "_x"},
        "lists": {"text": {"_x": {"about": "A reply.", "longest": 80}}},
        "given": {"facts": {"line_1": "Custom orders take 10 days."}},
        "expect": {"must_say": ["10 days"]},
    }
    assert write.grade(case, {"text": "Custom orders take 10 days.", "plain": False}).right
    missed = write.grade(case, {"text": "Custom orders take a while.", "plain": False})
    assert not missed.right and "10 days" in missed.why
    assert json.dumps(case)  # the case is plain data, as a file exam
