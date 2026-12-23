"""The leader of the social media team's workflows, ``social.lead`` (S46-06). No AI.

It hands out the steps of its workflow, then says where things stand, with a headline by the
workflow's key from ``catalog/social/words.json``. It stands in Zoya's job file, so she leads the
team's workflows although the owner does not talk to her directly (D43). The workflows added later
(the clip order, the week, the exports) register their own headline with :func:`register_headline`.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import date
from typing import Any

from sqlalchemy import select

from app.core.task_kinds import HandOut, TaskContext, TaskKind
from app.engine.workflows import next_parts
from app.extensions import db
from app.models.org import Member
from app.models.work import Workflow, WorkflowRun
from app.packs.social.platforms import word

KEY = "social.lead"
MONTH = "social_month"
# workflow key -> (context, name of the leader) -> the result with its headline
_headlines: dict[str, Callable[[TaskContext, str], dict[str, Any]]] = {}


def register_headline(workflow: str, made: Callable[[TaskContext, str], dict[str, Any]]) -> None:
    _headlines[workflow] = made


def workflow_key(context: TaskContext) -> str | None:
    return db.session.scalar(
        select(Workflow.key)
        .join(WorkflowRun, WorkflowRun.workflow_id == Workflow.id)
        .where(
            WorkflowRun.company_id == context.company_id,
            WorkflowRun.id == context.workflow_run_id,
        )
    )


def _result(context: TaskContext, key: str) -> dict[str, Any] | None:
    part = context.parts.get(key)
    return part.result if part is not None else None


def month_headline(context: TaskContext, name: str) -> dict[str, Any]:
    """ "Zoya planned 8 posts for January. They wait for your OK." or what went wrong."""
    made = _result(context, "material") or {}
    plan = _result(context, "plan")
    if plan is None or plan.get("stopped") or "plan_id" not in plan:
        return {"headline": word("headlines.social_month.stopped", name=name), "plan_id": None}
    count = int(plan.get("post_count") or 0)
    month = date.fromisoformat(made["month"]).strftime("%B") if made.get("month") else ""
    if not count:
        headline = word("headlines.social_month.nothing")
    elif count == 1:
        headline = word("headlines.social_month.planned_one", name=name, month=month)
    else:
        headline = word("headlines.social_month.planned", name=name, count=count, month=month)
    return {
        "headline": headline,
        "plan_id": plan["plan_id"],
        "posts": count,
        "by_code": bool(plan.get("by_code")),
    }


register_headline(MONTH, month_headline)


def run_lead(context: TaskContext) -> dict[str, Any]:
    if not context.parts:
        raise HandOut(next_parts(context))
    member = db.session.get(Member, context.member_id)
    name = member.display_name if member is not None else ""
    made = _headlines.get(workflow_key(context) or "")
    if made is not None:
        return made(context, name)
    done = [key for key, part in context.parts.items() if part.result is not None]
    return {"headline": word("headlines.done", count=len(done)), "steps": done}


LEAD_KIND = TaskKind(KEY, run_lead, asks="Please lead this work of the social media team.")
