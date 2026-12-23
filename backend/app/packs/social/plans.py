"""The month's plan of posts (S46-06, D285): Zoya's proposal, and the owner's **Use this plan**.

The workflow ``social_month`` runs the machine step ``social.material`` (code's lists) and Zoya's
``ab.pick_posts.month``. Its receiver ``social.plan`` keeps one ``proposed`` plan with its posts,
each with the slot's day and time, code's material line and the cited reasons; an older proposed
plan of the same month becomes ``outdated``. Nothing is ordered, written or posted then (D81):
only the owner's press accepts the ticked posts, skips the others and emits
``social.plan_accepted``, which the clip order of the video team listens to (S46-07). The texts of
the week are asked by the week's job (S46-09).
"""

from __future__ import annotations

import uuid
from datetime import date
from typing import Any

from app.core.errors import AppError, NotFoundError, ValidationFailedError
from app.core.history import Actor, audit, emit_event
from app.core.scope import scoped
from app.core.task_kinds import TaskContext
from app.core.transaction import transaction
from app.engine.tools.receivers import Receiver
from app.extensions import db
from app.models.work import Task, Workflow, WorkflowRun
from app.packs.social import posts as states
from app.packs.social import settings as social_settings
from app.packs.social.material import first_of_next
from app.packs.social.models import SocialPlan, SocialPost
from app.packs.social.platforms import platforms, said, word, words
from app.services.work.tasks import now_utc

KEY = "social.plan"
WORKFLOW = "social_month"
PROPOSED = "social.plan_proposed"
ACCEPTED = "social.plan_accepted"
MATERIAL_STEP = "material"


# --- The receiver of Zoya's plan -------------------------------------------------------------


def _part(context: TaskContext, key: str) -> dict[str, Any]:
    part = context.parts.get(key)
    return dict(part.result or {}) if part is not None else {}


def gather(context: TaskContext, settings: Any) -> dict[str, Any] | None:
    """What Zoya reads: the lists the machine step made, as they are (code's words only)."""
    made = _part(context, MATERIAL_STEP)
    return made or None


def _user_of(actor: Actor) -> int | None:
    return int(actor.id) if actor.kind == "user" and actor.id and actor.id.isdigit() else None


def keep(context: TaskContext, settings: Any, result: dict[str, Any]) -> dict[str, Any]:
    """One proposed plan and its proposed posts; an older proposed plan of the month becomes
    ``outdated``. The same step again (a retry) keeps the first plan."""
    company_id = context.company_id
    before = db.session.scalar(
        scoped(SocialPlan, company_id).where(SocialPlan.task_id == context.task_id)
    )
    if before is not None:
        return {"plan_id": str(before.id), "post_count": _count(before), "by_code": before.by_code}
    made = _part(context, MATERIAL_STEP)
    month = date.fromisoformat(made["month"])
    slots = {each["id"]: each for each in made.get("slots") or []}
    code = (made.get("code") or {}).get("material") or {}
    texts = {each["id"]: each["text"] for each in [*made.get("goals", []), *made.get("facts", [])]}
    known = platforms()
    from app.services.company.companies import get_company, origin_for

    actor = Actor(kind="member", id=str(context.member_id))
    with transaction():
        origin = origin_for(get_company(company_id), actor)
        older = list(
            db.session.scalars(
                scoped(SocialPlan, company_id)
                .where(SocialPlan.month == month, SocialPlan.state == "proposed")
                .with_for_update()
            )
        )
        for plan in older:
            _outdate(company_id, plan)
        plan = SocialPlan(
            id=uuid.uuid4(),
            company_id=company_id,
            task_id=context.task_id,
            month=month,
            goals=list(made.get("goals") or []),
            facts=list(made.get("facts") or []),
            by_code=bool(result.get("by_code")),
            state="proposed",
            data_origin=origin,
            attributes={
                "problems": list(result.get("problems") or []),
                "by_model": bool(result.get("by_model")),
            },
        )
        db.session.add(plan)
        db.session.flush()
        count = 0
        for pick in result.get("posts") or []:
            slot, material = slots.get(pick.get("slot")), code.get(pick.get("material"))
            if slot is None or material is None:
                continue
            new_clip = pick.get("as") == "new_clip"
            platform = known[slot["platform"]]
            kind = "clip" if new_clip else material["kind"]
            form = platform.format_for(kind, None if new_clip else material.get("shape"))
            if form is None:
                continue
            db.session.add(
                SocialPost(
                    id=uuid.uuid4(),
                    company_id=company_id,
                    plan_id=plan.id,
                    platform=platform.key,
                    format=form.key,
                    day=date.fromisoformat(slot["day"]),
                    at=slot.get("at") or "",
                    material=material | {"id": pick["material"], "slot": slot["id"]},
                    new_clip=new_clip,
                    because=[texts[each] for each in pick.get("because") or [] if each in texts],
                    state="proposed",
                    data_origin=origin,
                )
            )
            count += 1
        db.session.flush()
        details = {
            "plan_id": str(plan.id),
            "month": month.isoformat(),
            "posts": count,
            "by_code": plan.by_code,
            "outdated": [str(each.id) for each in older],
        }
        audit(
            company_id,
            PROPOSED,
            actor=actor,
            target_type="social_plan",
            target_id=plan.id,
            details=details,
        )
        emit_event(company_id, PROPOSED, details)
    return {"plan_id": str(plan.id), "post_count": count, "by_code": plan.by_code}


def stopped(context: TaskContext, settings: Any, reason: str) -> None:
    """Zoya could not plan (for example the AI may not read this company yet): nothing is kept,
    and the leader says so."""
    return None


RECEIVER = Receiver(KEY, gather, keep, stopped)


def _count(plan: SocialPlan) -> int:
    return len(posts_of(plan.company_id, plan.id))


def _outdate(company_id: uuid.UUID, plan: SocialPlan) -> None:
    """A plan made outdated by a newer one: it and its posts that are still open."""
    plan.state = "outdated"
    for post in posts_of(company_id, plan.id):
        if post.state in states.OPEN:
            states.move(post, "outdated")


def posts_of(company_id: uuid.UUID, plan_id: uuid.UUID) -> list[SocialPost]:
    return list(
        db.session.scalars(
            scoped(SocialPost, company_id)
            .where(SocialPost.plan_id == plan_id)
            .order_by(SocialPost.day, SocialPost.seq)
        )
    )


# --- The owner's press -------------------------------------------------------------------------


def accept(
    company_id: uuid.UUID, plan_id: uuid.UUID, ticked: list[uuid.UUID], *, actor: Actor
) -> SocialPlan:
    """**Use this plan**: the ticked posts are planned (or wait for their short clip), the others
    are skipped; an older accepted plan of the month becomes ``outdated`` with its open posts. One
    transaction. No clip is ordered and no text is asked here: the event does the one, the week's
    job the other."""
    with transaction():
        plan = db.session.scalar(
            scoped(SocialPlan, company_id).where(SocialPlan.id == plan_id).with_for_update()
        )
        if plan is None:
            raise NotFoundError(word("errors.no_plan"), code="plan_not_found")
        if plan.state != "proposed":
            raise AppError(word("errors.answered"), code="plan_answered", status=409)
        rows = posts_of(company_id, plan.id)
        wanted = set(ticked)
        if not wanted or not wanted <= {row.id for row in rows}:
            message = word("errors.not_a_post")
            raise ValidationFailedError(message, fields=[{"field": "post_ids", "message": message}])
        planned, skipped, clips = [], [], 0
        for row in rows:
            if row.id in wanted:
                states.move(row, "waiting_for_clip" if row.new_clip else "planned")
                planned.append(str(row.id))
                clips += int(row.new_clip)
            else:
                states.move(row, "skipped")
                skipped.append(str(row.id))
        older = list(
            db.session.scalars(
                scoped(SocialPlan, company_id)
                .where(
                    SocialPlan.month == plan.month,
                    SocialPlan.state == "accepted",
                    SocialPlan.id != plan.id,
                )
                .with_for_update()
            )
        )
        for each in older:
            _outdate(company_id, each)
        plan.state = "accepted"
        plan.decided_by = _user_of(actor)
        plan.decided_at = now_utc()
        details = {
            "plan_id": str(plan.id),
            "month": plan.month.isoformat(),
            "planned": planned,
            "skipped": skipped,
            "new_clips": clips,
            "outdated": [str(each.id) for each in older],
        }
        audit(
            company_id,
            ACCEPTED,
            actor=actor,
            target_type="social_plan",
            target_id=plan.id,
            details=details,
        )
        emit_event(company_id, ACCEPTED, {"plan_id": str(plan.id), "clips": clips > 0})
    return plan


# --- Plan the month (the owner's press) ------------------------------------------------------


def _workflow(company_id: uuid.UUID) -> Workflow | None:
    return db.session.scalar(scoped(Workflow, company_id).where(Workflow.key == WORKFLOW))


def month_asked(today: date, asked: str | None) -> date:
    """This month by default; the owner may ask for the next one too, never an earlier one."""
    if not asked:
        return today.replace(day=1)
    try:
        month = date.fromisoformat(f"{asked[:7]}-01")
    except ValueError as error:
        raise ValidationFailedError(word("errors.bad_month")) from error
    if month not in (today.replace(day=1), first_of_next(today)):
        raise ValidationFailedError(word("errors.bad_month"))
    return month


def month_of_text(today: date, asked: str | None) -> date:
    """The month of "YYYY-MM" to look at, any month; this month when none is said."""
    if not asked:
        return today.replace(day=1)
    try:
        return date.fromisoformat(f"{asked[:7]}-01")
    except ValueError as error:
        raise ValidationFailedError(word("errors.bad_month")) from error


def start(company_id: uuid.UUID, *, actor: Actor, month: str | None = None) -> tuple[Task, bool]:
    """**Plan the month**: the workflow starts at once for the month asked (the rest of this month
    by default), at most once a day for one month. Returns the leader's task and whether it is
    new."""
    from app.engine.workflows import start_workflow
    from app.services.company.companies import get_company, today_in

    social_settings.needed(company_id)
    if _workflow(company_id) is None:
        raise AppError(word("errors.no_zoya"), code="no_social_team", status=409)
    today = today_in(get_company(company_id))
    planned = month_asked(today, month)
    return start_workflow(
        company_id,
        WORKFLOW,
        actor=actor,
        idempotency_key=f"{WORKFLOW}:owner:{today.isoformat()}:{planned.isoformat()[:7]}",
        more={"month": planned.isoformat()},
    )


def planning(company_id: uuid.UUID) -> Task | None:
    """Zoya's open run of the month's plan, while she is at it."""
    from app.services.work.tasks import FINISHED

    return db.session.scalar(
        scoped(Task, company_id)
        .join(WorkflowRun, WorkflowRun.id == Task.workflow_run_id)
        .join(Workflow, Workflow.id == WorkflowRun.workflow_id)
        .where(Workflow.key == WORKFLOW, Task.parent_id.is_(None), Task.status.not_in(FINISHED))
        .order_by(Task.created_at.desc())
        .limit(1)
    )


# --- What the page shows ---------------------------------------------------------------------


def ordered_texts(post: SocialPost) -> dict[str, str]:
    """The texts of a post in the order of its platform's layout (JSONB keeps no order)."""
    found = dict(post.texts or {})
    platform = platforms().get(post.platform)
    order = [line.label for line in platform.layout] if platform else []
    return {
        **{label: found[label] for label in order if label in found},
        **{label: text for label, text in found.items() if label not in order},
    }


def post_out(post: SocialPost, language: str = "en") -> dict[str, Any]:
    platform = platforms().get(post.platform)
    form = next((each for each in platform.formats if each.key == post.format), None)
    material = dict(post.material or {})
    source = dict(material.get("source") or {})
    return {
        "id": str(post.id),
        "plan_id": str(post.plan_id),
        "platform": post.platform,
        "platform_name": said(platform.name.model_dump(), language) if platform else post.platform,
        "format": post.format,
        "format_label": said(form.label.model_dump(), language) if form else post.format,
        "day": post.day.isoformat(),
        "at": post.at,
        "state": post.state,
        "state_label": said(words()["post_states"][post.state], language),
        "new_clip": post.new_clip,
        "clip_file_id": str(post.clip_file_id) if post.clip_file_id else None,
        "material": {
            "kind": material.get("kind"),
            "title": material.get("title"),
            "line": material.get("text"),
            "about": material.get("about") or "",
            "shape": material.get("shape"),
            "seconds": material.get("seconds"),
            "source": {
                "type": source.get("type"),
                "id": source.get("id"),
                "file_ids": list(source.get("file_ids") or []),
                "link": source.get("link"),
            },
        },
        "because": list(post.because or []),
        "texts": ordered_texts(post),
        "texts_plain": post.texts_plain,
        "show_price": post.show_price,
        "posted_at": post.posted_at.isoformat() if post.posted_at else None,
        "posted_link": post.posted_link,
    }


def plan_out(plan: SocialPlan, language: str = "en") -> dict[str, Any]:
    return {
        "id": str(plan.id),
        "month": plan.month.isoformat(),
        "state": plan.state,
        "state_label": said(words()["plan_states"][plan.state], language),
        "by_code": plan.by_code,
        "goals": [str(each.get("text") or "") for each in plan.goals or []],
        "facts": [str(each.get("text") or "") for each in plan.facts or []],
        "problems": list((plan.attributes or {}).get("problems") or []),
        "decided_at": plan.decided_at.isoformat() if plan.decided_at else None,
        "created_at": plan.created_at.isoformat() if plan.created_at else None,
        "posts": [post_out(each, language) for each in posts_of(plan.company_id, plan.id)],
    }


def plans_of_month(company_id: uuid.UUID, month: date) -> list[SocialPlan]:
    """Every plan of the month, newest first."""
    return list(
        db.session.scalars(
            scoped(SocialPlan, company_id)
            .where(SocialPlan.month == month)
            .order_by(SocialPlan.seq.desc())
        )
    )
