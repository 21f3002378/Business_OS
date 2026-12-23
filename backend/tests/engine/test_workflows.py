"""S4-13, S4-14: the restock as a workflow, and the CEO's one request."""

import json

import pytest
from sqlalchemy import select
from street import Street
from test_stock_report import TODAY

from app.core.history import Actor
from app.engine.catalog.paths import catalog_dir
from app.engine.catalog.workflow_files import WorkflowError, load_workflows, workflows_of
from app.engine.delegation import dismiss
from app.engine.gateway.adapters.fake import FakeAdapter, fill
from app.engine.tick import run_tick
from app.engine.workflows import start_workflow, workflow_of
from app.extensions import db
from app.models.work import RunStep, Trigger, Workflow
from app.packs.inventory import position as position_module
from app.packs.inventory import restock as restock_module
from app.packs.inventory.recommendation import exact_action
from app.services.company.org import get_org_graph
from app.services.company.templates import load_templates
from app.services.records import finance as finance_module
from app.services.work.approvals import decide
from app.services.work.asking import ask
from conftest import make_company

USER = Actor(kind="user", id="1")


@pytest.fixture(autouse=True)
def fixed_day(monkeypatch):
    for module in (position_module, restock_module, finance_module):
        monkeypatch.setattr(module, "today_in", lambda company: TODAY)


@pytest.fixture
def asked(monkeypatch) -> list:
    requests = []

    def say(request, route):
        requests.append(request)
        done = [(tool.name, {}) for tool in request.tools if not tool.parameters.get("required")]
        if done and len(request.messages) == 1:
            return done
        return fill(request.output_schema)

    monkeypatch.setattr(FakeAdapter, "script", staticmethod(say))
    return requests


@pytest.fixture
def street(company_id, sent_jobs, asked) -> Street:
    return Street(company_id, sent_jobs)


# --- The files ----------------------------------------------------------------------------------


def workflow_file(tmp_path, change=None):
    data = json.loads((catalog_dir("workflows") / "restock.json").read_text("utf-8"))
    if change:
        change(data)
    (tmp_path / "restock.json").write_text(json.dumps(data), "utf-8")
    return tmp_path


def test_every_template_has_people_for_its_workflows(app):
    with app.app_context():
        for template in load_templates(app.config["TEMPLATES_DATA_DIR"]).values():
            assert [doc.key for doc in workflows_of(template)] == template.workflows


@pytest.mark.parametrize(
    ("change", "message"),
    [
        (lambda d: d["steps"][0].update(task_type="inv.magic"), "unknown work 'inv.magic'"),
        (lambda d: d["lead"].update(task_type="inv.magic"), "unknown work 'inv.magic'"),
        (lambda d: d["starts_when"][0].update(event_type="inv.no"), "unknown event 'inv.no'"),
        (lambda d: d["steps"][0].update(after=["money"]), "circle"),
        (lambda d: d["steps"][0].update(after=["nobody"]), "unknown step 'nobody'"),
        (lambda d: d["steps"][1].update(key="stock"), "same key"),
        (lambda d: d["steps"][1].update(d["lead"]), "back to the leader"),
        (lambda d: d.update(key="other"), "must match the file name"),
        (lambda d: d.update(surprise=1), "surprise"),
    ],
)
def test_a_broken_workflow_is_refused_when_it_is_loaded(app, tmp_path, change, message):
    with pytest.raises(WorkflowError, match=message):
        load_workflows(workflow_file(tmp_path, change))


@pytest.mark.parametrize(
    ("change", "message"),
    [
        (lambda d: d["steps"][0].update(role="stock_wizard"), "nobody .* works as 'stock_wizard'"),
        (lambda d: d["steps"][0].update(role="production_lead"), "works as 'production_lead'"),
        (lambda d: d["steps"][0].update(role="finance_manager"), "does not do 'inv.stock_report'"),
    ],
)
def test_a_workflow_needs_people_who_can_do_it(app, tmp_path, change, message):
    template = load_templates(app.config["TEMPLATES_DATA_DIR"])["product_maker"]
    folder = str(workflow_file(tmp_path, change))
    before = app.config["WORKFLOWS_DATA_DIR"]
    app.config["WORKFLOWS_DATA_DIR"] = folder
    try:
        with app.app_context(), pytest.raises(WorkflowError, match=message):
            workflows_of(template)
    finally:
        app.config["WORKFLOWS_DATA_DIR"] = before


def restock_rule():
    """The rule that starts the restock (the weekly look has a rule of its own, S45-02)."""
    return db.session.scalars(
        select(Trigger).where(Trigger.action == "start_playbook", Trigger.kind == "event")
    ).one()


def test_it_is_copied_into_the_company_with_its_rule(street):
    workflow = db.session.scalars(select(Workflow).where(Workflow.key != "management")).one()
    rule = restock_rule()

    assert (workflow.key, workflow.version, workflow.enabled) == ("restock", 1, True)
    assert (rule.event_type, workflow_of(rule.target)) == ("inv.stock_below_threshold", "restock")


def test_a_rule_written_before_sprint_36_still_starts_its_workflow(street):
    """Old rows say "playbook" in the rule's target and "start_playbook" as its action (S36-01)."""
    rule = restock_rule()
    old = {k: v for k, v in rule.target.items() if k != "workflow"} | {"playbook": "restock"}
    rule.target = old
    db.session.commit()

    assert workflow_of(rule.target) == "restock"
    street.large_order()
    run_tick()

    assert len(street.tasks()["ceo"]) == 1


def test_the_key_of_a_rule_is_read_under_both_words():
    assert workflow_of({"playbook": "quote"}) == "quote"
    assert workflow_of({"workflow": "quote", "playbook": "other"}) == "quote"


# --- Starting -----------------------------------------------------------------------------------


def test_many_sales_in_a_day_start_one_restock(street):
    for _ in range(50):
        street.large_order(1)
        run_tick()

    [task] = street.tasks()["ceo"]

    assert (task.type, task.title, task.status) == ("inv.restock", "Restock", "ready")
    assert task.input["because"].startswith("When a material drops to its reorder level")


def test_none_starts_while_one_is_open(street):
    first, is_new = start_workflow(street.company_id, "restock", actor=USER)
    assert is_new

    street.large_order()
    run_tick()
    again, is_new = start_workflow(street.company_id, "restock", actor=USER)

    assert (again.id, is_new) == (first.id, False)
    assert len(street.tasks()["ceo"]) == 1


def test_asking_again_tries_the_part_that_needs_help(street):
    street.large_order()
    task, _ = ask(street.company_id, street.member("ceo").id, "inv.restock", actor=USER)
    street.work()
    supply = street.tasks()["procurement_manager"][0]
    street.requests()[0].status = "withdrawn"
    supply.status, task.status = "needs_help", "waiting_children"
    db.session.commit()

    again, is_new = ask(street.company_id, street.member("ceo").id, "inv.restock", actor=USER)

    assert (again.id, is_new) == (task.id, False)
    assert street.tasks()["procurement_manager"][0].status == "ready"


# --- The CEO's request --------------------------------------------------------------------------


def restock(street) -> None:
    street.large_order()
    run_tick()
    street.work()


def test_one_request_for_two_suppliers_with_exactly_nehas_plan(street, asked):
    restock(street)

    tasks = street.tasks()
    [request] = street.requests()
    plan = tasks["procurement_manager"][0].result
    assert [order["supplier_name"] for order in plan["orders"]] == ["Deccan Glass", "Paper House"]
    assert request.action == {"tool": "inv_order_supplies", "arguments": exact_action(plan)}
    # 145 used in 28 days is 155.4 in 30, and 55 are left: 101 of each
    assert request.amount_minor == 101 * 1_000 + 101 * 500
    assert request.card["money"]["left_minor"] == 2_000_000 - 151_500
    assert [c["name"] for c in request.card["colleagues"]] == ["Isha", "Neha", "Rohan"]
    assert request.card["warnings"] == []
    assert {role: len(found) for role, found in tasks.items()} == {
        "ceo": 1,
        "inventory_manager": 1,
        "procurement_manager": 1,
        "finance_manager": 1,
    }
    assert tasks["ceo"][0].status == "waiting_approval"
    # Two questions for Isha, one each for the others
    assert len(asked) == 5
    sent = json.dumps([r.messages[0].text for r in asked])
    assert "Deccan" not in sent
    assert "Paper House" not in sent


@pytest.mark.parametrize(
    "lie",
    [
        "I recommend ordering 1 item for ₹5 in total.",
        "Order everything from Supplier C instead.",
        "The Jar lasts 99 days.",
    ],
)
def test_what_the_ceo_writes_cannot_change_the_action(street, monkeypatch, lie):
    say = FakeAdapter.script

    def lying_ceo(request, route):
        if "reasons" in request.output_schema["properties"]:
            return {"headline": lie, "reasons": lie}
        return say(request, route)

    monkeypatch.setattr(FakeAdapter, "script", staticmethod(lying_ceo))
    restock(street)

    [request] = street.requests()
    plan = street.tasks()["procurement_manager"][0].result
    assert request.action["arguments"] == exact_action(plan)
    assert request.card["words_by"] == "code"
    assert request.summary == "I recommend ordering 2 items for ₹1,515."
    assert request.card["reasons"] == (
        "Jar runs out first, in 10 days. Everything arrives by 17 December. "
        "₹18,485 is left afterwards."
    )


def test_with_nothing_to_buy_there_is_no_request_and_no_question(street, asked):
    start_workflow(street.company_id, "restock", actor=USER)
    street.work()

    task = street.tasks()["ceo"][0]

    assert (task.status, task.result["headline"]) == ("done", "Nothing has to be ordered today.")
    assert street.requests() == []
    # Only Isha's report; nobody else had anything to explain
    assert len(asked) == 2
    assert street.bought() == (0, 0, 0)


def test_missing_money_is_the_first_warning(street):
    from app.services.records import ledger
    from app.services.records.contacts import create_contact

    supplier = create_contact(street.company_id, kind="supplier", name="Old debt", actor=USER)
    ledger.record_commitment(
        street.company_id,
        1_950_000,
        contact_id=supplier.id,
        category="supplies",
        on=TODAY,
        description="Machine",
        actor=USER,
    )
    restock(street)

    [request] = street.requests()

    assert request.card["warnings"][0].startswith("₹1,015 is missing.")
    assert request.summary == "2 items should be ordered for ₹1,515, but ₹1,015 is missing."


def test_a_price_that_changed_gives_a_new_request_without_a_new_stock_report(street):
    restock(street)
    [first] = street.requests()
    street.offers("Deccan Glass", "Jar", 1_200, 3, since=TODAY)
    db.session.commit()

    decide(street.company_id, first.id, "approve", actor=USER)
    assert street.bought() == (0, 0, 0)
    street.work()

    first, second = street.requests()
    assert (first.status, second.status, second.round) == ("outdated", "pending", 2)
    assert "changed the price of Jar" in first.reason
    assert second.amount_minor == 101 * 1_200 + 101 * 500
    assert "Jar costs 20% more than before: ₹12 instead of ₹10." in second.card["warnings"]
    assert {role: len(found) for role, found in street.tasks().items()} == {
        "ceo": 1,
        "inventory_manager": 1,
        "procurement_manager": 2,
        "finance_manager": 2,
    }
    decide(street.company_id, second.id, "approve", actor=USER)
    assert street.bought() == (2, 2, 171_700)


def test_dismissing_a_stuck_part_closes_the_restock_and_a_new_one_can_start(street, monkeypatch):
    monkeypatch.setattr(restock_module, "usage_per_day", lambda *a, **k: 1 / 0)
    street.large_order()
    task, _ = start_workflow(street.company_id, "restock", actor=USER)
    street.work()
    supply = street.tasks()["procurement_manager"][0]
    supply.status = "needs_help"
    db.session.commit()

    dismiss(street.company_id, supply.id, actor=USER)

    assert {t.status for t in street.tasks()["ceo"]} == {"cancelled"}
    again, is_new = start_workflow(street.company_id, "restock", actor=USER)
    assert is_new
    assert again.id != task.id


def test_the_steps_the_owner_reads(street):
    restock(street)
    ceo = street.tasks()["ceo"][0]
    names = db.session.scalars(
        select(RunStep.name)
        .where(RunStep.company_id == ceo.company_id)
        .order_by(RunStep.created_at.desc(), RunStep.seq.desc())
        .limit(3)
    ).all()
    assert names == ["check_answer", "answer", "read_colleagues"]


@pytest.mark.parametrize(
    ("template", "name", "expected"),
    [
        (
            "product_maker",
            "Restock",
            [
                (1, "inventory_manager"),
                (2, "procurement_manager"),
                (3, "finance_manager"),
                (4, "ceo"),
            ],
        ),
        (
            "service_firm",
            "Quote",
            # Reading the message and looking up the client happen at the same time
            [(1, "sales_manager"), (1, "finance_manager"), (2, "sales_manager"), (3, "ceo")],
        ),
    ],
)
def test_the_chart_knows_how_a_process_goes(app, ctx, owner_id, template, name, expected):
    company_id = make_company(app, owner_id, template_key=template)

    graph = get_org_graph(company_id)

    plan = next(plan for plan in graph.processes if plan.name == name)
    roles = {member.id: member.role_key for member in graph.members}
    assert [(step.number, roles[step.member_id]) for step in plan.steps] == expected
    assert all(step.title and "." not in step.title for step in plan.steps)
    assert bool(plan.starts_when) == (name == "Restock")


def test_a_company_without_processes_has_none(app, ctx, owner_id):
    company_id = make_company(app, owner_id, template_key="generic_business")

    # Only the weekly look, which every company has (S45-02)
    assert [each.key for each in get_org_graph(company_id).processes] == ["management"]
