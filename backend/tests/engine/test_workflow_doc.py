"""S36-02: the workflow file of version 2. One valid file for each kind of step, and one invalid
file for each check. Old files, without ``kind`` and with ``one_for_each``, still load."""

import json

import pytest
from pydantic import ValidationError

from app.engine.catalog.workflow_doc import CallStep, JobStep, WaitStep, WorkflowDoc, WorkStep
from app.engine.catalog.workflow_files import WorkflowError, load_workflows
from app.engine.tools import jobs


@pytest.fixture
def registered(monkeypatch):
    """A fake job, a fake reader of facts and a fake maker of subjects."""
    monkeypatch.setitem(jobs._jobs, "fake_cut", jobs.Job("fake_cut", "background", lambda *a: {}))
    monkeypatch.setitem(jobs._facts, "fake_facts", lambda company_id, subject: {"long": True})
    monkeypatch.setitem(jobs._makers, "fake_order", lambda *a: {"order_id": "1"})


def doc(**changes) -> dict:
    base = {
        "key": "film",
        "version": 1,
        "title": "Make a film",
        "lead": {"role": "ceo", "task_type": "inv.restock"},
        "about": "order_id",
        "facts_from": "fake_facts",
        "steps": [
            {"key": "plan", "role": "inventory_manager", "task_type": "inv.stock_report"},
            {"key": "cut", "kind": "job", "job": "fake_cut", "after": ["plan"]},
            {
                "key": "ok",
                "kind": "wait",
                "event_type": "film.approved",
                "after": ["cut"],
                "remind_after_hours": 24,
                "default_after_hours": 72,
                "default": {"approved": True},
            },
            {
                "key": "music",
                "kind": "workflow",
                "workflow": "score",
                "subject": "fake_order",
                "after": ["ok"],
                "when": {"fact": "long", "equals": True},
            },
        ],
    }
    return base | changes


def test_a_file_with_all_four_kinds_is_valid(registered):
    parsed = WorkflowDoc.model_validate(doc())

    assert [type(step) for step in parsed.steps] == [WorkStep, JobStep, WaitStep, CallStep]
    assert parsed.steps[3].when.fact == "long"
    assert parsed.steps[2].default == {"approved": True}


def test_an_old_file_still_loads():
    old = {
        "key": "quote",
        "version": 1,
        "title": "Quote",
        "lead": {"role": "a", "task_type": "x.lead"},
        "one_for_each": "enquiry_id",
        "steps": [{"key": "one", "role": "b", "task_type": "x.one"}],
    }
    parsed = WorkflowDoc.model_validate(old)

    assert parsed.about == "enquiry_id"
    assert isinstance(parsed.steps[0], WorkStep)
    assert WorkflowDoc.model_validate(parsed.model_dump(mode="json")) == parsed


@pytest.mark.parametrize(
    ("change", "message"),
    [
        (lambda d: d["steps"].append(dict(d["steps"][0])), "same key"),
        (lambda d: d["steps"][1].update(after=["nowhere"]), "unknown step"),
        (lambda d: d["steps"][0].update(after=["cut"]), "circle"),
        (lambda d: d["steps"][0].update(role="ceo", task_type="inv.restock"), "back to the leader"),
        (lambda d: d.pop("about"), "needs 'about'"),
        (lambda d: d.pop("facts_from"), "no facts_from"),
        (lambda d: d["steps"][2].pop("default"), "go together"),
        (lambda d: d["steps"][2].pop("event_type"), "event_type"),
        (lambda d: d["steps"][3].update(workflow="film"), "its own workflow"),
        (lambda d: d["steps"][3]["when"].update(above=3), "exactly one"),
        (lambda d: d["steps"][1].update(color="red"), "color"),
        (lambda d: d["steps"][1].update(kind="magic"), "kind"),
    ],
)
def test_a_broken_file_is_refused(change, message):
    broken = doc()
    change(broken)

    with pytest.raises(ValidationError, match=message):
        WorkflowDoc.model_validate(broken)


def test_an_event_that_starts_a_run_must_say_what_it_is_about():
    started = doc()
    started["steps"] = [started["steps"][0]]
    started["facts_from"] = None
    started["starts_when"] = [{"key": "s", "label": "When it comes", "event_type": "film.asked"}]

    with pytest.raises(ValidationError, match="about_from"):
        WorkflowDoc.model_validate(started)

    started["starts_when"][0]["about_from"] = "order_id"
    assert WorkflowDoc.model_validate(started).starts_when[0].about_from == "order_id"


def write(folder, **docs):
    for key, content in docs.items():
        (folder / f"{key}.json").write_text(json.dumps(content), encoding="utf-8")


def test_a_job_that_no_pack_registered_is_refused_when_loaded(tmp_path, app):
    write(tmp_path, film=doc())

    with app.app_context(), pytest.raises(WorkflowError, match="job 'fake_cut'"):
        load_workflows(tmp_path)


def test_a_workflow_that_calls_a_missing_one_or_a_circle_is_refused(tmp_path, app, registered):
    with app.app_context():
        write(tmp_path, film=doc())
        with pytest.raises(WorkflowError, match="no such workflow"):
            load_workflows(tmp_path)

        score = doc(key="score", about="order_id")
        score["steps"] = [
            {"key": "back", "kind": "workflow", "workflow": "film", "subject": "same"}
        ]
        score["facts_from"] = None
        write(tmp_path, score=score)
        with pytest.raises(WorkflowError, match="calls itself"):
            load_workflows(tmp_path)
