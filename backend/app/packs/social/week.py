"""The week's posts: the workflow ``social_week``, the owner's presses on a post (S46-09, D289).

Every Monday at 8:00 (or at the owner's **Make this week's pack**, once a day) the job
``social.week`` looks at the accepted posts of the next seven days and asks Nikhil for the texts of
each planned post that has none: one event ``social.post_due`` a post, which his event rule turns
into one task (D287). A post whose short clip is not ready says so; a post of an earlier week that
was not marked posted stays where it is, and the page lists it (nothing changes by itself, D185).

**I posted it** is the owner's mark, never the app's: the app posts nothing (D103). **Not this
one** skips a post. **Write again** asks for new texts, once for each version of them.
"""

from __future__ import annotations

import re
import uuid
from collections.abc import Mapping
from datetime import date, datetime, timedelta
from typing import Any

from app.core.errors import AppError, NotFoundError, ValidationFailedError
from app.core.history import Actor, audit, emit_event
from app.core.scope import scoped
from app.core.task_kinds import TaskContext
from app.core.transaction import transaction
from app.extensions import db
from app.models.work import Task, Workflow
from app.packs.social import posts as states
from app.packs.social.leading import register_headline
from app.packs.social.models import SocialPlan, SocialPost
from app.packs.social.platforms import plan_rules, word
from app.services.work.tasks import now_utc

WORKFLOW = "social_week"
WEEK_JOB = "social.week"
POST_DUE = "social.post_due"
POSTED = "social.posted"
SKIPPED = "social.post_skipped"
PRICE_SET = "social.show_price_set"
DAYS = 7
# In a post's attributes: the version of its texts last asked for, and the one kept
ASKED = "texts_asked"
ASKED_AT = "texts_asked_at"
WRITTEN = "texts_written"
# A writing asked for longer ago than this may be asked again (its task may have been lost)
ASK_AGAIN_AFTER = timedelta(hours=6)
# The states in which a post is part of a week
IN_WEEK = ("planned", "waiting_for_clip", "written", "ready", "posted")
NOT_POSTED = ("planned", "waiting_for_clip", "written", "ready")
_LINK = re.compile(r"^https?://[^\s/$.?#][^\s]*$", re.I)


def monday_of(day: date) -> date:
    return day - timedelta(days=day.weekday())


def _today(company_id: uuid.UUID) -> date:
    from app.services.company.companies import get_company, today_in

    return today_in(get_company(company_id))


# --- Asking for texts ------------------------------------------------------------------------


def _version(post: SocialPost, key: str) -> int:
    value = (post.attributes or {}).get(key)
    return int(value) if isinstance(value, int) else 0


def writing_asked(post: SocialPost) -> bool:
    """A writing was asked for and is not kept yet (and was asked lately)."""
    if _version(post, ASKED) <= _version(post, WRITTEN):
        return False
    when = (post.attributes or {}).get(ASKED_AT)
    try:
        asked_at = datetime.fromisoformat(str(when))
    except ValueError:
        return False
    return now_utc() - asked_at < ASK_AGAIN_AFTER


def ask_texts(company_id: uuid.UUID, post: SocialPost, *, again: bool = False) -> bool:
    """Emit ``social.post_due`` for one post, in the caller's transaction. Not when a writing is
    on its way, and (unless ``again``) not when the post has its texts. True when asked."""
    if post.state not in ("planned", "waiting_for_clip", "written", "ready"):
        return False
    if writing_asked(post) or (post.texts and not again):
        return False
    version = max(_version(post, ASKED), _version(post, WRITTEN)) + 1
    post.attributes = {
        **(post.attributes or {}),
        ASKED: version,
        ASKED_AT: now_utc().isoformat(),
    }
    emit_event(company_id, POST_DUE, {"post_id": str(post.id), "version": version})
    return True


def _week_posts(company_id: uuid.UUID, first: date, last: date) -> list[SocialPost]:
    """The posts of accepted plans between the two days, in day order."""
    return list(
        db.session.scalars(
            scoped(SocialPost, company_id)
            .join(SocialPlan, SocialPlan.id == SocialPost.plan_id)
            .where(
                SocialPlan.state == "accepted",
                SocialPost.day >= first,
                SocialPost.day <= last,
                SocialPost.state.in_(IN_WEEK),
            )
            .order_by(SocialPost.day, SocialPost.seq)
        )
    )


def earlier_not_posted(company_id: uuid.UUID, before: date) -> list[SocialPost]:
    """Posts of accepted plans whose day is past and that nobody marked as posted."""
    return list(
        db.session.scalars(
            scoped(SocialPost, company_id)
            .join(SocialPlan, SocialPlan.id == SocialPost.plan_id)
            .where(
                SocialPlan.state == "accepted",
                SocialPost.day < before,
                SocialPost.state.in_(NOT_POSTED),
            )
            .order_by(SocialPost.day, SocialPost.seq)
        )
    )


def week_job(company_id: uuid.UUID, task_id: uuid.UUID, settings: Mapping[str, Any]) -> dict:
    """The job ``social.week``: ask the texts of this week's planned posts, count where each
    stands. No model, and no post changes its state here."""
    today = _today(company_id)
    last = today + timedelta(days=DAYS - 1)
    most = plan_rules().most_posts_a_week
    asked = 0
    with transaction():
        found = list(
            db.session.scalars(
                scoped(SocialPost, company_id)
                .where(
                    SocialPost.id.in_([each.id for each in _week_posts(company_id, today, last)])
                )
                .order_by(SocialPost.day, SocialPost.seq)
                .with_for_update()
            )
        )
        for post in found:
            if asked >= most:
                break
            if post.state == "planned" and not post.texts and ask_texts(company_id, post):
                asked += 1
    counts = {
        "ready": sum(each.state in ("ready", "posted") for each in found),
        "texts": sum(each.state in ("planned", "written") for each in found),
        "clips": sum(each.state == "waiting_for_clip" for each in found),
    }
    earlier = earlier_not_posted(company_id, today)
    return {
        "first": today.isoformat(),
        "last": last.isoformat(),
        "posts": len(found),
        "asked": asked,
        "earlier": len(earlier),
        **counts,
    }


def week_headline(context: TaskContext, name: str) -> dict[str, Any]:
    part = context.parts.get("week")
    made = dict(part.result or {}) if part is not None else {}
    if not made.get("posts"):
        return {"headline": word("headlines.social_week.none"), **made}
    headline = word(
        "headlines.social_week.posts",
        count=made["posts"],
        ready=made.get("ready", 0),
        texts=made.get("texts", 0),
        clips=made.get("clips", 0),
    )
    return {"headline": headline, **made}


register_headline(WORKFLOW, week_headline)


def start(company_id: uuid.UUID, *, actor: Actor) -> tuple[Task, bool]:
    """**Make this week's pack**: the week's run at once, at most once a day."""
    from app.engine.workflows import start_workflow

    if db.session.scalar(scoped(Workflow, company_id).where(Workflow.key == WORKFLOW)) is None:
        raise AppError(word("errors.no_zoya_week"), code="no_social_team", status=409)
    today = _today(company_id)
    return start_workflow(
        company_id,
        WORKFLOW,
        actor=actor,
        idempotency_key=f"{WORKFLOW}:owner:{today.isoformat()}",
    )


# --- The owner's presses on one post ---------------------------------------------------------


def post_of(company_id: uuid.UUID, post_id: uuid.UUID) -> SocialPost:
    post = db.session.scalar(scoped(SocialPost, company_id).where(SocialPost.id == post_id))
    if post is None:
        raise NotFoundError(word("errors.no_post"), code="post_not_found")
    return post


def _locked(company_id: uuid.UUID, post_id: uuid.UUID) -> SocialPost:
    post = db.session.scalar(
        scoped(SocialPost, company_id).where(SocialPost.id == post_id).with_for_update()
    )
    if post is None:
        raise NotFoundError(word("errors.no_post"), code="post_not_found")
    return post


def _user_of(actor: Actor) -> int | None:
    return int(actor.id) if actor.kind == "user" and actor.id and actor.id.isdigit() else None


def mark_posted(
    company_id: uuid.UUID, post_id: uuid.UUID, link: str | None, *, actor: Actor
) -> SocialPost:
    """**I posted it**: the owner's word, with the link of the post if given. Twice: the same."""
    link = (link or "").strip() or None
    if link is not None and (len(link) > 300 or not _LINK.match(link)):
        message = word("errors.bad_link")
        raise ValidationFailedError(message, fields=[{"field": "link", "message": message}])
    with transaction():
        post = _locked(company_id, post_id)
        if post.state == "posted":
            return post
        if post.state not in ("written", "ready"):
            key = "errors.not_ready" if post.state in ("planned", "waiting_for_clip") else None
            raise AppError(word(key or "errors.post_over"), code="post_not_ready", status=409)
        states.move(post, "posted")
        post.posted_by = _user_of(actor)
        post.posted_at = now_utc()
        post.posted_link = link
        details = {"post_id": str(post.id), "platform": post.platform, "link": bool(link)}
        audit(
            company_id,
            POSTED,
            actor=actor,
            target_type="social_post",
            target_id=post.id,
            details=details,
        )
        emit_event(company_id, POSTED, details)
    return post


def skip(company_id: uuid.UUID, post_id: uuid.UUID, *, actor: Actor) -> SocialPost:
    """**Not this one**: the post is skipped; twice: the same."""
    with transaction():
        post = _locked(company_id, post_id)
        if post.state == "skipped":
            return post
        if post.state not in states.OPEN or post.state == "proposed":
            raise AppError(word("errors.post_over"), code="post_over", status=409)
        states.move(post, "skipped")
        details = {"post_id": str(post.id), "platform": post.platform}
        audit(
            company_id,
            SKIPPED,
            actor=actor,
            target_type="social_post",
            target_id=post.id,
            details=details,
        )
        emit_event(company_id, SKIPPED, details)
    return post


def write_again(company_id: uuid.UUID, post_id: uuid.UUID, *, actor: Actor) -> bool:
    """**Write again**: Nikhil writes the texts once more. Pressed again while he is at it, it
    asks nothing more. True when a writing was asked."""
    with transaction():
        post = _locked(company_id, post_id)
        if post.state not in ("planned", "waiting_for_clip", "written", "ready"):
            raise AppError(word("errors.post_over"), code="post_over", status=409)
        asked = ask_texts(company_id, post, again=True)
        if asked:
            audit(
                company_id,
                POST_DUE,
                actor=actor,
                target_type="social_post",
                target_id=post.id,
                details={"post_id": str(post.id), "again": True},
            )
    return asked


def set_show_price(
    company_id: uuid.UUID, post_id: uuid.UUID, value: bool, *, actor: Actor
) -> SocialPost:
    """**Show the price**: the price of the product becomes a fact of the post (D287), and the
    texts are written again. Only a post of a product."""
    with transaction():
        post = _locked(company_id, post_id)
        source = (post.material or {}).get("source") or {}
        if source.get("type") != "item":
            message = word("errors.no_price")
            raise ValidationFailedError(message, fields=[{"field": "value", "message": message}])
        if post.state not in ("planned", "waiting_for_clip", "written", "ready"):
            raise AppError(word("errors.post_over"), code="post_over", status=409)
        if post.show_price != bool(value):
            post.show_price = bool(value)
            details = {"post_id": str(post.id), "value": bool(value)}
            audit(
                company_id,
                PRICE_SET,
                actor=actor,
                target_type="social_post",
                target_id=post.id,
                details=details,
            )
            emit_event(company_id, PRICE_SET, details)
            ask_texts(company_id, post, again=True)
    return post
