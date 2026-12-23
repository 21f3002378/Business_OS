"""Tara's answers (sprint 44): asking, keeping, listing.

The model chooses a dataset and a function from lists; code runs it and checks every number
in the sentences (D122, D31). Nothing here changes a business record: it keeps the answer, an
audit row and an event.
"""

from __future__ import annotations

import json
import uuid
from dataclasses import dataclass
from functools import cache
from typing import Any

from app.core.errors import AppError, NotFoundError, ValidationFailedError
from app.core.history import Actor, audit, emit_event
from app.core.scope import scoped
from app.core.task_kinds import TaskContext
from app.core.transaction import transaction
from app.engine.catalog.paths import catalog_file
from app.engine.tools.receivers import Receiver
from app.extensions import db
from app.models.analysis import AnalysisResult
from app.services.company import posts
from app.services.work import tasks

POST = "analyst"
QUESTION = "ab.analyse.question"
KEY = "analysis.result"
LEAST, MOST = 3, 300
NO_TARA = "Add Tara, the Analyst, first."


@cache
def _examples_file() -> dict[str, Any]:
    return json.loads(catalog_file("analysis", "examples.json").read_text(encoding="utf-8"))


def examples_for(packs: list[str], language: str = "en") -> list[str]:
    """The example questions of this company: the core ones and those of its packs."""
    found = _examples_file()["examples"]
    lines = list(found.get("core", []))
    for key in packs:
        lines += found.get(key, [])
    return [each.get(language) or each["en"] for each in lines]


def ask(company_id: uuid.UUID, question: str, *, actor: Actor, user_id: int | None) -> uuid.UUID:
    """The owner's question becomes a task for Tara. Returns the task id."""
    text = " ".join(question.split())
    if not LEAST <= len(text) <= MOST:
        raise ValidationFailedError(f"Write the question in {LEAST} to {MOST} letters.")
    member = posts.holder_of(company_id, POST)
    if member is None or member.kind != "ai":
        raise AppError(NO_TARA, code="no_analyst", status=409)
    task, _ = tasks.create_task(
        company_id,
        type=QUESTION,
        title="A question about the numbers",
        member=member,
        actor=actor,
        input={"question": text, "asked_by": "owner", "user_id": user_id},
    )
    return task.id


def list_results(
    company_id: uuid.UUID, *, limit: int = 10, before: int | None = None
) -> list[AnalysisResult]:
    query = scoped(AnalysisResult, company_id).order_by(AnalysisResult.seq.desc()).limit(limit)
    if before is not None:
        query = query.where(AnalysisResult.seq < before)
    return list(db.session.scalars(query))


def result_by_task(company_id: uuid.UUID, task_id: uuid.UUID) -> AnalysisResult | None:
    return db.session.scalars(
        scoped(AnalysisResult, company_id).where(AnalysisResult.task_id == task_id)
    ).first()


def latest_price_check(company_id: uuid.UUID) -> dict[str, Any] | None:
    """The cards of the newest finished price check, as the task kept them."""
    from app.models.work import Task

    found = db.session.scalars(
        scoped(Task, company_id)
        .where(Task.type == "an.price_check", Task.status == "done")
        .order_by(Task.created_at.desc())
    ).first()
    return dict(found.result) if found and found.result else None


def get_result(company_id: uuid.UUID, result_id: uuid.UUID) -> AnalysisResult:
    found = db.session.scalars(
        scoped(AnalysisResult, company_id).where(AnalysisResult.id == result_id)
    ).one_or_none()
    if found is None:
        raise NotFoundError("This answer was not found.")
    return found


def _write(
    context: TaskContext,
    values: dict[str, Any],
    *,
    event: str,
    details: dict[str, Any],
    question: str | None = None,
    asked_by: str | None = None,
    new: bool = False,
) -> AnalysisResult:
    """One row, once per task (a task run again changes its row, never adds a second). A task
    with several answers (the weekly charts) asks for a new row each time."""
    with transaction():
        found = None if new else result_by_task(context.company_id, context.task_id)
        if found is None:
            found = AnalysisResult(
                id=uuid.uuid4(),
                company_id=context.company_id,
                task_id=context.task_id,
                member_id=context.member_id,
                question=question or context.input.get("question", ""),
                asked_by=asked_by or context.input.get("asked_by", "post"),
                user_id=context.input.get("user_id"),
                data_origin="generated",
            )
            db.session.add(found)
        for key, value in values.items():
            setattr(found, key, value)
        db.session.flush()
        actor = Actor(kind="member", id=str(context.member_id))
        audit(
            context.company_id,
            event,
            actor=actor,
            target_type="analysis_result",
            target_id=found.id,
            details=details,
        )
        emit_event(context.company_id, event, details | {"result_id": str(found.id)})
    return found


def keep_result(context: TaskContext, result: dict[str, Any]) -> dict[str, Any]:
    state = result["state"]
    found = _write(
        context,
        {
            "dataset": result.get("dataset"),
            "function": result.get("function"),
            "settings": result.get("settings") or {},
            "state": state,
            "table_rows": result.get("table") or [],
            "table_columns": result.get("columns") or [],
            "chart": result.get("chart") or {},
            "facts": result.get("facts") or [],
            "sentences": result.get("sentences")
            or ([result["note"]] if state == "needs_help" else []),
            "plain": bool(result.get("plain")),
            "language": result.get("language") or "en",
        },
        event="analysis.answered",
        details={"state": state, "function": result.get("function")},
    )
    return {"state": state, "result_id": str(found.id)}


@cache
def _weekly_file() -> dict[str, Any]:
    return json.loads(catalog_file("analysis", "weekly.json").read_text(encoding="utf-8"))


def fixed_answer(
    company_id: uuid.UUID, dataset: str, function: str, settings: dict[str, Any], question: str
) -> dict[str, Any] | None:
    """A function that code chose, run on the records, with code's own plain sentences. None
    when the company has no such dataset or there is nothing in it."""
    from app.engine.abilities import analyse as an
    from app.engine.abilities.analyse import AnalyseSettings

    offer = an.make_offer({"question": question, "datasets": [{"key": dataset}]}, company_id)
    if dataset not in offer.docs:
        return None
    choice = {"dataset": dataset, "function": function, "settings": settings}
    result = an.work_out(offer, choice)
    if result.empty:
        return None
    lines = [an._hidden(line, offer.aliases) for line in result.facts]
    sentences = an.plain_sentences(lines, AnalyseSettings(), offer.language)
    return an.answered(offer, choice, result, sentences, True, [])


def weekly_charts(context: TaskContext, packs: list[str]) -> list[dict[str, Any]]:
    """The fixed charts of the week, each kept as an answer ``asked_by: schedule``. Returns what
    the weekly result shows."""
    wanted = _weekly_file()
    ordered = [each for key in packs for each in wanted["charts"].get(key, [])]
    ordered += wanted["charts"].get("core", [])
    shown: list[dict[str, Any]] = []
    for each in ordered:
        if len(shown) >= wanted["most"]:
            break
        answer = fixed_answer(
            context.company_id,
            each["dataset"],
            each["function"],
            each["settings"],
            each["question"],
        )
        if answer is None:
            continue
        found = _write(
            context,
            {
                "dataset": answer["dataset"],
                "function": answer["function"],
                "settings": answer["settings"],
                "state": "answered",
                "table_rows": answer["table"],
                "table_columns": answer["columns"],
                "chart": answer["chart"],
                "facts": answer["facts"],
                "sentences": answer["sentences"],
                "plain": True,
                "language": answer["language"],
            },
            event="analysis.answered",
            details={"state": "answered", "function": answer["function"], "weekly": True},
            question=each["question"],
            asked_by="schedule",
            new=True,
        )
        shown.append(
            {
                "result_id": str(found.id),
                "title": each["question"],
                "chart": answer["chart"],
                "columns": answer["columns"],
                "rows": answer["table"],
                "sentences": answer["sentences"],
            }
        )
    return shown


def keep_scheduled(
    context: TaskContext, values: dict[str, Any], *, question: str, details: dict[str, Any]
) -> AnalysisResult:
    """One more answer of a scheduled task that makes several (the price check, S44-13): a new
    row each time, ``asked_by: schedule``, with its audit and event."""
    return _write(
        context,
        values,
        event="analysis.answered",
        details=details,
        question=question,
        asked_by="schedule",
        new=True,
    )


@dataclass(frozen=True)
class _Asker:
    """What ``_write`` reads of a task, for a machine step that has no task context."""

    company_id: uuid.UUID
    task_id: uuid.UUID
    member_id: uuid.UUID | None
    input: dict[str, Any]


def keep_fixed(
    company_id: uuid.UUID,
    task_id: uuid.UUID,
    member_id: uuid.UUID | None,
    answer: dict[str, Any],
    *,
    question: str,
    details: dict[str, Any],
) -> AnalysisResult:
    """One answer of a fixed analysis that a post's machine step ran with no model (the social
    team's "What worked", S46-10): a new row each time, ``asked_by: post``, with its audit and
    event. ``answer`` is what ``fixed_answer`` gave."""
    return _write(
        _Asker(company_id, task_id, member_id, {}),
        {
            "dataset": answer["dataset"],
            "function": answer["function"],
            "settings": answer["settings"],
            "state": "answered",
            "table_rows": answer["table"],
            "table_columns": answer["columns"],
            "chart": answer["chart"],
            "facts": answer["facts"],
            "sentences": answer["sentences"],
            "plain": True,
            "language": answer["language"],
        },
        event="analysis.answered",
        details=details,
        question=question,
        asked_by="post",
        new=True,
    )


def stop_result(context: TaskContext, reason: str) -> None:
    _write(
        context,
        {"state": "needs_help", "sentences": [reason], "plain": True},
        event="analysis.stopped",
        details={"state": "needs_help"},
    )


def gather(context: TaskContext, settings: Any) -> dict[str, Any] | None:
    """The owner's words. The ability finds the datasets of the company itself."""
    question = str(context.input.get("question") or "").strip()
    return {"question": question} if question else None


def keep(context: TaskContext, settings: Any, result: dict[str, Any]) -> dict[str, Any]:
    return keep_result(context, result)


def stopped(context: TaskContext, settings: Any, reason: str) -> None:
    stop_result(context, reason)


RECEIVER = Receiver(KEY, gather, keep, stopped)
