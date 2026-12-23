"""S3-12, S3-13, S3-14: job descriptions, the agent loop, tools and the permission gate."""

import ast
import json
import uuid
from datetime import UTC

import pytest
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select

from app.config import BACKEND_DIR
from app.core.errors import NotFoundError
from app.engine.agent import (
    PREAMBLE,
    PREAMBLE_WITH_FACTS,
    Brief,
    answer_from_facts,
    look_up,
    run_agent,
    system_prompt,
)
from app.engine.catalog.paths import catalog_dir
from app.engine.execution import execute_task
from app.engine.gateway.adapters.fake import FakeAdapter, _default
from app.engine.gateway.types import ModelTurn, ToolResult, UserText
from app.engine.tools import registry as tool_registry
from app.engine.tools.registry import Tool, get_action, get_tool, register_tools
from app.extensions import db
from app.models.company import Company
from app.models.org import Member
from app.models.work import RunStep, Task, Trigger
from app.models.workforce import EmployeeSpec
from app.packs.inventory.tools import TOOLS
from app.services.company.specs import RoleError, get_job, load_roles
from app.services.company.templates import load_templates
from conftest import make_company
from crew import make_spec, reload

SCHEMA = {"type": "object", "properties": {"say": {"type": "string"}}, "required": ["say"]}


class Word(BaseModel):
    model_config = ConfigDict(extra="forbid")
    word: str


@pytest.fixture
def test_tools():
    """Three tools: one reads, one refuses, one is not given to the employee."""

    def refuse(company_id, arguments):
        raise NotFoundError("There is no such word.")

    made = (
        Tool("t_company", "Which company", "Looked", "Look", lambda c, _: {"company": str(c)}),
        Tool("t_refuse", "Refuses", "Asked", "Ask", refuse, arguments=Word),
        Tool("t_secret", "Not for everyone", "Peeked", "Peek", lambda c, _: {"secret": True}),
        Tool(
            "t_other_pack",
            "Of another pack",
            "Looked",
            "Look",
            lambda c, _: {},
            pack="nobody_has_it",
        ),
    )
    register_tools(*made)
    yield
    for tool in made:
        del tool_registry._tools[tool.name]


class Talk:
    """An employee whose model says the scripted things, one after the other."""

    def __init__(self, crew, monkeypatch, spec) -> None:
        self.crew, self.requests, self.problems = crew, [], []
        self.lines = []
        crew.work = self._work
        self.member = crew.hire(**spec)
        monkeypatch.setattr(FakeAdapter, "script", staticmethod(self._say))

    def _work(self, context):
        check = lambda answer: self.problems.pop(0) if self.problems else []  # noqa: E731
        return {"answer": run_agent(context, Brief("Do the test work.", SCHEMA, check))}

    def _say(self, request, route):
        self.requests.append(request)
        line = self.lines.pop(0) if len(self.lines) > 1 else self.lines[0]
        return line

    def run(self, *lines) -> Task:
        self.lines = list(lines)
        task_id = self.crew.task(self.member)
        execute_task(task_id)
        return reload(task_id)


@pytest.fixture
def talk(crew, monkeypatch, test_tools):
    def start(**spec):
        return Talk(crew, monkeypatch, {"tools": ["t_company", "t_refuse", "t_other_pack"]} | spec)

    return start


def trace() -> list[tuple[str, str, str | None]]:
    steps = db.session.scalars(select(RunStep).order_by(RunStep.created_at, RunStep.seq))
    return [(step.kind, step.name, step.error) for step in steps]


# --- S3-12: role files ------------------------------------------------------------------------


def role_file(tmp_path, **changes):
    data = json.loads((catalog_dir("agents") / "inventory_manager.json").read_text("utf-8"))
    (tmp_path / "inventory_manager.json").write_text(json.dumps(data | changes), "utf-8")
    return tmp_path


def test_every_role_file_is_valid(app):
    assert load_roles(app.config["ROLES_DATA_DIR"])["inventory_manager"].version == 2


@pytest.mark.parametrize(
    "broken",
    [
        {"tools": ["inv_place_order"]},
        {"tools": ["inv_recent_use", "inv_recent_use"]},
        {"task_types": [{"key": "inv.unknown", "title": "x", "tier": "standard"}]},
        {"task_types": [{"key": "inv.stock_report", "title": "x", "tier": "best"}]},
        {
            "event_subscriptions": [
                {
                    "key": "e",
                    "label": "x",
                    "event_type": "inv.nope",
                    "task_type": "inv.stock_report",
                }
            ]
        },
        {
            "schedules": [
                {"key": "s", "label": "x", "cron": "0 8 * *", "task_type": "inv.stock_report"}
            ]
        },
        {"role": "someone_else"},
        {"budget": 5},
    ],
)
def test_a_role_that_names_something_unknown_is_refused(app, tmp_path, broken):
    with pytest.raises(RoleError):
        load_roles(role_file(tmp_path, **broken))


def test_every_template_role_exists_and_its_tools_come_with_the_templates_packs(app, ctx):
    roles = 0
    for template in load_templates(app.config["TEMPLATES_DATA_DIR"]).values():
        packs = {pack.key for pack in template.packs}
        for member in template.members:
            if member.role:
                roles += 1
                tools = get_job(member.role, member.also).tools
                needed = {(get_tool(name) or get_action(name)).pack for name in tools}
                assert needed - {None} <= packs
    assert roles == 11


def test_a_new_company_gets_its_employees_first_job_description(ctx, company_id):
    member = db.session.scalars(
        select(Member).where(
            Member.company_id == company_id, Member.role_key == "inventory_manager"
        )
    ).one()
    spec = db.session.scalars(select(EmployeeSpec).where(EmployeeSpec.member_id == member.id)).one()

    assert member.current_spec_id == spec.id
    assert (spec.version, spec.status, spec.created_by) == (1, "active", "role:inventory_manager:2")
    triggers = db.session.scalars(select(Trigger).order_by(Trigger.key)).all()
    assert [(t.key, t.kind, t.cron, t.event_type) for t in triggers] == [
        ("ceo.morning_brief", "schedule", "0 8 * * *", None),
        ("inventory_manager.weekly_stock_report", "schedule", "0 8 * * 1", None),
        ("management.weekly", "schedule", "0 10 * * 1", None),
        ("restock.stock_below_threshold", "event", None, "inv.stock_below_threshold"),
    ]
    due = triggers[1].next_run_at.astimezone(UTC)
    assert (due.weekday(), due.hour, due.minute) == (0, 2, 30)


def test_a_company_without_packs_has_only_the_work_of_its_head(app, ctx, owner_id):
    make_company(app, owner_id, template_key="generic_business")

    spec = db.session.scalars(select(EmployeeSpec)).one()
    assert spec.created_by == "role:general_manager:2"
    # The head's morning brief and the weekly look it leads (S45-02)
    keys = sorted(db.session.scalars(select(Trigger.key)))
    assert keys == ["general_manager.morning_brief", "management.weekly"]


# --- S3-13: the loop ----------------------------------------------------------------------------


def test_tools_then_an_answer(talk):
    employee = talk()

    task = employee.run([("t_company", {})], {"say": "Done."})

    assert (task.status, task.result) == ("done", {"answer": {"say": "Done."}})
    assert trace() == [
        ("model", "answer", None),
        ("tool", "t_company", None),
        ("model", "answer", None),
        ("code", "check_answer", None),
    ]
    question, turn, result = employee.requests[-1].messages
    assert isinstance(question, UserText)
    assert isinstance(turn, ModelTurn)
    assert isinstance(result, ToolResult)
    assert result.output == {"company": str(employee.crew.company_id)}


def test_a_run_can_be_read_step_by_step_afterwards(talk):
    talk().run([("t_company", {})], {"say": "Done."})

    steps = db.session.scalars(select(RunStep).order_by(RunStep.seq)).all()

    assert [step.seq for step in steps] == [1, 2, 3, 4]
    assert "system" in steps[0].input
    assert steps[0].output == {"tool_calls": [{"tool": "t_company", "arguments": {}}]}
    assert steps[1].output.keys() == {"company"}
    assert steps[2].output == {"answer": {"say": "Done."}}
    assert steps[3].output == {"problems": []}


def test_a_model_that_never_stops_is_stopped_at_eight_calls(talk):
    employee = talk()

    task = employee.run([("t_company", {})])

    assert task.status == "needs_help"
    assert task.status_reason == "It did not finish within 8 questions to the AI model."
    assert len(employee.requests) == 8
    assert task.result is None


def test_a_wrong_answer_gets_one_correction(talk):
    employee = talk()
    employee.problems = [["The number 5 is wrong."]]

    task = employee.run({"say": "5"}, {"say": "6"})

    assert task.result == {"answer": {"say": "6"}}
    last = employee.requests[-1].messages[-1]
    assert "- The number 5 is wrong." in last.text


def test_after_a_second_wrong_answer_the_kind_of_work_decides(talk):
    employee = talk()
    employee.problems = [["Wrong."], ["Still wrong."], ["Never asked."]]

    task = employee.run({"say": "5"})

    assert task.result == {"answer": None}
    assert len(employee.requests) == 2


def test_a_run_adds_up_its_cost(talk):
    from app.models.work import Run

    talk().run([("t_company", {})], {"say": "Done."})

    run = db.session.scalars(select(Run)).one()
    assert (run.tokens_in, run.tokens_out) == (400, 100)
    assert run.cost_micros == 400 * 2 + 100 * 10


def test_the_fixed_rules_come_first_and_the_job_follows():
    spec = make_spec(out_of_scope=["Placing orders."])

    prompt = system_prompt(spec)

    assert prompt.startswith(PREAMBLE)
    assert "Your job: tester. Help the tests." in prompt
    assert "You are responsible for:\n- Do the test work." in prompt
    assert "Not your job:\n- Placing orders." in prompt


# --- S4-10: one question with the facts ---------------------------------------------------------


def ask_with_facts(tool, arguments=None):
    def work(context):
        facts = look_up(context, tool, arguments)
        brief = Brief("Do the test work.", SCHEMA, lambda answer: [])
        return answer_from_facts(context, brief, facts)

    return work


def test_the_code_looks_up_the_facts_and_asks_once(talk):
    employee = talk()
    employee.crew.work = ask_with_facts("t_company")

    task = employee.run({"say": "Done."})

    assert (task.status, task.result) == ("done", {"say": "Done."})
    assert trace() == [
        ("tool", "t_company", None),
        ("model", "answer", None),
        ("code", "check_answer", None),
    ]
    (request,) = employee.requests
    assert request.tools == ()
    assert request.system.startswith(PREAMBLE_WITH_FACTS)
    assert str(employee.crew.company_id) in request.messages[0].text


@pytest.mark.parametrize("tool", ["t_secret", "t_other_pack", "t_refuse", "t_nothing"])
def test_facts_that_the_gate_refuses_stop_the_work_before_any_question(talk, tool):
    employee = talk()
    employee.crew.work = ask_with_facts(tool, {"word": "x"} if tool == "t_refuse" else None)

    task = employee.run({"say": "Done."})

    assert task.status == "needs_help"
    assert employee.requests == []
    assert [name for _, name, error in trace() if error] == [tool]


def test_no_model_is_called_in_a_web_request():
    """Only the runtime and the command line use the gateway; no route imports either."""
    users = set()
    for path in (BACKEND_DIR / "app").rglob("*.py"):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.ImportFrom) and node.module:
                names = {node.module, *(f"{node.module}.{alias.name}" for alias in node.names)}
            elif isinstance(node, ast.Import):
                names = {alias.name for alias in node.names}
            else:
                continue
            if any(f"{name}.".startswith("app.engine.gateway.") for name in names):
                parts = path.relative_to(BACKEND_DIR / "app").parts
                users.add(parts[1].removesuffix(".py") if parts[0] == "engine" else parts[0])
    # The gateway itself, the agent loop and its helpers (once the "runtime"), the command line.
    # ``abilities`` (pick_picture) only names the ``Picture`` type that a request carries (S41-09).
    allowed = {
        "gateway",
        "agent",
        "data_rule",
        "gate",
        "model_list",
        "steps",
        "cli",
        "abilities",
    }
    assert users <= allowed


# --- S3-14: tools and the gate ----------------------------------------------------------------


def test_the_model_sees_only_the_tools_of_the_job_and_the_company(talk):
    employee = talk()
    employee.run({"say": "Hi."})

    assert [tool.name for tool in employee.requests[0].tools] == ["t_company", "t_refuse"]
    assert employee.requests[0].tools[1].parameters == {
        "type": "object",
        "properties": {"word": {"type": "string"}},
        "required": ["word"],
    }


@pytest.mark.parametrize("name", ["t_secret", "t_other_pack", "delete_everything"])
def test_a_tool_outside_the_job_is_refused_and_recorded(talk, name):
    employee = talk()

    task = employee.run([(name, {})], {"say": "Sorry."})

    assert task.status == "done"
    assert employee.requests[-1].messages[-1].output == {"error": "You may not use this tool."}
    assert ("tool", name, "You may not use this tool.") in trace()


@pytest.mark.parametrize(
    ("arguments", "words"),
    [
        ({}, "word: Field required"),
        ({"word": 5}, "word: Input should be a valid string"),
        ({"word": "x", "company_id": str(uuid.uuid4())}, "company_id: Extra inputs"),
    ],
)
def test_bad_arguments_give_the_model_a_plain_error(talk, arguments, words):
    employee = talk()

    task = employee.run([("t_refuse", arguments)], {"say": "Sorry."})

    assert task.status == "done"
    assert words in employee.requests[-1].messages[-1].output["error"]


def test_a_rule_of_the_business_reaches_the_model_as_an_error(talk):
    employee = talk()

    employee.run([("t_refuse", {"word": "x"})], {"say": "Sorry."})

    assert employee.requests[-1].messages[-1].output == {"error": "There is no such word."}


def test_a_tool_never_sees_another_companys_data(app, ctx, owner_id, shop):
    """The company comes from the running task; a tool has no argument for it."""
    for tool in TOOLS:
        assert "company" not in json.dumps(tool.arguments.model_json_schema())
    shop.stock(shop.wax, "10")
    other = make_company(app, owner_id, name="Other")

    assert get_tool("inv_items_to_reorder").run(other, None) == {"to_reorder": [], "enough": []}
    with pytest.raises(NotFoundError):
        use = get_tool("inv_recent_use")
        use.run(other, use.arguments(item="Soy wax"))


def test_prompts_and_tools_name_no_company_and_no_contact(app, crew, shop, monkeypatch):
    """S3-11: also not for samples, because people may type real names there."""
    from app.core.history import Actor
    from app.packs.inventory.orders import Line
    from app.packs.inventory.purchasing import place_purchase_order
    from app.services.company.companies import today_in
    from app.services.records.contacts import create_contact

    company = db.session.get_one(Company, crew.company_id)
    company.name = "Zephyr Private Works"
    create_contact(
        company.id,
        kind="supplier",
        name="Quillon Traders",
        email="quillon@example.com",
        phone="+91 98765 43210",
        actor=Actor.system(),
    )
    shop.stock(shop.wax, "1", on=today_in(company))
    place_purchase_order(
        company.id,
        supplier_id=shop.supplier,
        lines=[Line(shop.wax, "5")],
        on=today_in(company),
        actor=Actor.system(),
    )
    manager = crew.member("inventory_manager")
    task_id = crew.task(manager, type="inv.stock_report", title="Stock report")
    sent = []

    def listen(request, route):
        sent.append(repr(request))
        return _default(request, route)

    monkeypatch.setattr(FakeAdapter, "script", staticmethod(listen))
    execute_task(task_id)

    everything = " ".join(sent)
    assert "Soy wax" in everything
    assert "already_on_order" in everything
    for private in ("Zephyr", "Quillon", "quillon@", "98765", "Deccan", "Meera"):
        assert private not in everything
