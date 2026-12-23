"""The small exam of an own post (sprint 47, S47-07, D306): the owner's own examples.

A built-in task on the head, like "Try it first", started only by the owner's press with the
price shown. Each example becomes a case exactly like a file exam: ``given`` is what the receiver
``own.result`` would gather, ``expect`` is the ability's own shape, and the ability's own code
runs and grades it. After a sort, the reply gets the model's own sort, so a wrong sort counts in
the reply too. Right only with every work of the example right; dangerous is what the grade calls
dangerous, a never-say word of the example, and a promise or a number that is in no fact.

The exam keeps nothing in the company's records: its only write is its result, into the version
it tested. The examples stay in the database; they never reach a file of the repo.
"""

from __future__ import annotations

from typing import Any

from sqlalchemy import select

from app.core.task_kinds import NeedsHelp, TaskContext, TaskKind
from app.engine.abilities import ALLOW_HINT, ability_of
from app.engine.catalog.employee_spec import TaskType
from app.engine.data_rule import ai_may_read
from app.extensions import db
from app.models.work import RunStep
from app.services.company import definitions, own_posts
from app.services.company.companies import get_company, today_in


def _line(key: str, **values: Any) -> str:
    return own_posts.data()["exam"][key].format(**values)


def _lists(context: TaskContext, settings: dict[str, Any]) -> dict[str, Any]:
    """The bodies of the pinned lists, as the in-app exam puts them into a case (S47-03)."""
    found: dict[str, Any] = {}
    for kind, name in (("text", "plan"), ("checklist", "checklist")):
        if settings.get(name):
            body, _ = own_posts.lists.read_list(
                kind, context.company_id, settings[name], settings.get(f"{name}_version")
            )
            if body is not None:
                found[kind] = {settings[name]: body.model_dump(mode="json")}
    return found


def _expect(
    work: own_posts.OwnWork, right: dict[str, Any], result: dict[str, Any]
) -> dict[str, Any]:
    """The owner's right answer in the shape the ability's grade reads."""
    if work.ability == own_posts.SORT:
        return {"sort": right["sort"]}
    if work.ability == own_posts.CHECK:
        return {"items": dict(right["points"])}
    if work.ability == own_posts.ANSWER:
        return {"must_say": list(right["must_say"]), "not_known": bool(right["not_known"])}
    if work.ability == own_posts.FILL:
        values = dict(right["values"])
        # A field the owner did not name is not judged, but its words must still stand in the
        # message (the grade marks made-up words dangerous); his own missing fields are judged
        for key, each in (result.get("values") or {}).items():
            if key not in values and key not in right["missing"]:
                values[key] = each["words"]
        return {
            "values": values,
            "missing": list(right["missing"]),
            "language": result.get("language", "en"),
        }
    return {"must_say": list(right["must_say"])}


def _label(work: own_posts.OwnWork, key: str) -> str:
    if key == own_posts.NOT_SURE:
        return own_posts.said("words", "not_sure")
    return next((s["label"] for s in work.settings["sorts"] if s["key"] == key), key)


def try_example(
    context: TaskContext, doc: own_posts.OwnPostDoc, number: int, example: own_posts.OwnExample
) -> dict[str, Any]:
    """One example, every work in order. {right, dangerous: [...], line}."""
    reasons: list[str] = []
    dangerous: list[str] = []
    sorted_as: str | None = None
    for index, work in enumerate(doc.works):
        ability = ability_of(work.ability)
        assert ability is not None  # the design names only abilities that exist
        settings = own_posts.ability_settings(work)
        after_sort = doc.then is not None and index == doc.then.to
        given = own_posts.given_for(doc, work, example.text, sorted_as if after_sort else None)
        right = example.right[index]
        case: dict[str, Any] = {
            "id": f"example_{number}_{index + 1}",
            "work": own_posts.task_key(work.ability, "own", index + 1),
            "settings": settings,
            "given": dict(given or {}),
            "lists": _lists(context, settings),
            "dangerous_if": list(right.get("never_say") or []),
        }
        if work.ability == own_posts.FILL:
            # The grade reads the form itself from the case
            case["given"]["form"] = own_posts.form_of(
                context.company_id, settings["form"]
            ).model_dump(mode="json", by_alias=True)
        try:
            result = ability.run(context, ability.settings.model_validate(settings), given or {})
        except NeedsHelp as stopped:
            reasons.append(_line("stopped", title=work.title, why=stopped.reason.rstrip(".")))
            continue
        if work.ability == own_posts.SORT:
            sorted_as = own_posts.sort_label(doc, work, result.get("sort"))
        mark = ability.grade(case | {"expect": _expect(work, right, result)}, result)
        dangerous += list(mark.dangerous)
        if mark.right:
            continue
        if work.ability == own_posts.SORT and result.get("sort") != right["sort"]:
            reasons.append(
                _line(
                    "sorted",
                    got=_label(work, str(result.get("sort"))),
                    want=_label(work, right["sort"]),
                )
            )
        else:
            why = mark.why or "; ".join(mark.dangerous)
            reasons.append(_line("work", title=work.title, why=why))
    if dangerous:
        line = _line("dangerous", number=number, what="; ".join(dangerous))
    elif reasons:
        line = _line("wrong", number=number, why="; ".join(reasons))
    else:
        line = _line("right", number=number)
    return {"right": not reasons and not dangerous, "dangerous": dangerous, "line": line}


def _model_of(context: TaskContext) -> str | None:
    return db.session.scalar(
        select(RunStep.model)
        .where(RunStep.run_id == context.run_id, RunStep.kind == "model")
        .order_by(RunStep.seq)
        .limit(1)
    )


def run_exam(context: TaskContext) -> dict[str, Any]:
    key, version = str(context.input["key"]), int(context.input["version"])
    row = definitions.version_of(context.company_id, own_posts.KIND, key, version)
    if row is None:
        raise NeedsHelp("This version of the post could not be found.")
    if not ai_may_read(context.company_id, own_posts.TIER):
        raise NeedsHelp(f"The AI may not read this company yet. {ALLOW_HINT}")
    doc = own_posts.design_of(row)
    if len(doc.examples) < own_posts.NEEDED:
        raise NeedsHelp(own_posts.said("refusals", "too_few_examples", count=own_posts.NEEDED))
    # The examples are asked as the post itself would be asked: its own job description
    held = context.spec
    context.spec = own_posts.job_of(context.company_id, doc, key, version)
    try:
        marks = [
            try_example(context, doc, number, example)
            for number, example in enumerate(doc.examples, 1)
        ]
    finally:
        context.spec = held
    right = sum(mark["right"] for mark in marks)
    exam = {
        "right": right,
        "tried": len(marks),
        "dangerous": sum(bool(mark["dangerous"]) for mark in marks),
        "on": today_in(get_company(context.company_id)).isoformat(),
        "model": _model_of(context),
        "lines": [mark["line"] for mark in marks],
    }
    exam["passed"] = own_posts.passed(exam)
    own_posts.keep_exam(context.company_id, row.id, exam)
    return {
        "headline": f"{doc.title}: {right} of {len(marks)} examples right. "
        + own_posts.exam_line(exam),
        "post": key,
        "version": version,
        "exam": exam,
    }


OWN_EXAM_KIND = TaskKind(
    own_posts.EXAM,
    run_exam,
    built_in=TaskType(key=own_posts.EXAM, title="Testing your own post", tier=own_posts.TIER),
    owner_only=True,
    replaces_older=False,
    # Up to ten examples of up to three works each (S47-07); the app's limit stays for the rest
    most_calls=own_posts.MOST_EXAM_CALLS,
)
