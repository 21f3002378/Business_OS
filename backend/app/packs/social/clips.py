"""Short clips from another team for a plan of posts: the workflow ``social_clips`` (S46-07, D286).

The owner's **Use this plan** emits ``social.plan_accepted`` with ``clips: true`` when the plan has
posts that wait for a new short clip. That starts ``social_clips``, about the plan. Its ``order``
step calls the other team's workflow with the subject maker ``social_clip_order``: **one internal
order a plan**, from the one talk all its new clips come from (Zoya's checks, S46-05), with as many
clips as the plan asks. The other team does the rest, with the owner's presses as for every clip
order. The job ``social.attach_clips`` then puts each final clip on its post in day order; a post
left without one stays waiting and says so (D185). Who makes the clips is a pack that registered a
:class:`~app.packs.social.readers.ClipSource`; this module knows no other pack.
"""

from __future__ import annotations

import uuid
from collections.abc import Mapping
from datetime import timedelta
from typing import Any

from app.core.history import Actor, audit, emit_event
from app.core.scope import scoped
from app.core.task_kinds import NeedsHelp, TaskContext
from app.core.transaction import transaction
from app.engine.packs import enabled_packs
from app.engine.tools.jobs import JobFailed
from app.extensions import db
from app.packs.social import posts as states
from app.packs.social.leading import register_headline
from app.packs.social.models import SocialPlan, SocialPost
from app.packs.social.platforms import word
from app.packs.social.readers import ClipSource, clip_source

WORKFLOW = "social_clips"
MAKER = "social_clip_order"
ATTACH_JOB = "social.attach_clips"
CLIPS_ATTACHED = "social.clips_attached"
CLIP_READY = "social.clip_ready"
# In a post's attributes: the final clip's own words, and why a post still waits
CLIP = "clip"
NOTE = "note"


def _source(company_id: uuid.UUID) -> ClipSource:
    found = clip_source(set(enabled_packs(company_id)))
    if found is None:
        raise NeedsHelp(word("clips.no_team"))
    return found


def _plan(company_id: uuid.UUID, plan_id: uuid.UUID) -> SocialPlan:
    plan = db.session.scalar(scoped(SocialPlan, company_id).where(SocialPlan.id == plan_id))
    if plan is None:
        raise NeedsHelp(word("errors.no_plan"))
    return plan


def waiting_posts(company_id: uuid.UUID, plan_id: uuid.UUID) -> list[SocialPost]:
    """The plan's posts that wait for a new clip, in day order."""
    return list(
        db.session.scalars(
            scoped(SocialPost, company_id)
            .where(
                SocialPost.plan_id == plan_id,
                SocialPost.new_clip.is_(True),
                SocialPost.state == "waiting_for_clip",
            )
            .order_by(SocialPost.day, SocialPost.seq)
        )
    )


def _talk_of(post: SocialPost) -> uuid.UUID | None:
    source = (post.material or {}).get("source") or {}
    if source.get("type") != "order" or not source.get("id"):
        return None
    try:
        return uuid.UUID(str(source["id"]))
    except ValueError:
        return None


def clip_order(
    company_id: uuid.UUID, settings: Mapping[str, Any], parent: Mapping[str, str]
) -> dict[str, str]:
    """The subject maker ``social_clip_order``: the plan's one internal order of clips."""
    plan = _plan(company_id, uuid.UUID(str(parent["plan_id"])))
    if plan.state != "accepted":
        raise NeedsHelp(word("clips.not_accepted"))
    waiting = waiting_posts(company_id, plan.id)
    if not waiting:
        raise NeedsHelp(word("clips.none_asked"))
    talks = {_talk_of(each) for each in waiting}
    if len(talks) != 1 or None in talks:
        # Zoya's checks allow new clips from one talk only; anything else is our mistake
        raise NeedsHelp(word("clips.two_talks"))
    platforms = list(dict.fromkeys(each.platform for each in waiting))
    return _source(company_id).order(
        company_id,
        talk_id=talks.pop(),
        asked_by=plan.id,
        count=len(waiting),
        settings=settings,
        platforms=platforms,
    )


def attach_clips(company_id: uuid.UUID, task_id: uuid.UUID, settings: Mapping[str, Any]) -> dict:
    """The job ``social.attach_clips``: each final clip of the plan's order on its post, in day
    order; a post with no clip left says "The video team made fewer clips than asked." A post
    that now has its clip and is due within the week is asked for its texts."""
    from app.packs.social import week
    from app.services.company.companies import get_company, today_in

    try:
        plan_id = uuid.UUID(str(settings["plan_id"]))
    except (KeyError, ValueError) as error:
        raise JobFailed(word("errors.no_plan")) from error
    try:
        finals = _source(company_id).finals(company_id, plan_id)
    except NeedsHelp as stopped:
        raise JobFailed(str(stopped)) from stopped
    today = today_in(get_company(company_id))
    attached: list[str] = []
    missing: list[str] = []
    actor = Actor.system()
    with transaction():
        waiting = list(
            db.session.scalars(
                scoped(SocialPost, company_id)
                .where(
                    SocialPost.plan_id == plan_id,
                    SocialPost.new_clip.is_(True),
                    SocialPost.state == "waiting_for_clip",
                )
                .order_by(SocialPost.day, SocialPost.seq)
                .with_for_update()
            )
        )
        used = {
            str(each)
            for each in db.session.scalars(
                scoped(SocialPost, company_id)
                .where(SocialPost.plan_id == plan_id, SocialPost.clip_file_id.is_not(None))
                .with_only_columns(SocialPost.clip_file_id)
            )
        }
        free = [each for each in finals if each["file_id"] not in used]
        for post, clip in zip(waiting, free, strict=False):
            post.clip_file_id = uuid.UUID(clip["file_id"])
            kept = {key: value for key, value in (post.attributes or {}).items() if key != NOTE}
            post.attributes = kept | {
                CLIP: {key: clip.get(key) for key in ("title", "hook", "seconds")}
            }
            states.move(post, "planned")
            attached.append(str(post.id))
            emit_event(company_id, CLIP_READY, {"post_id": str(post.id)})
        for post in waiting[len(free) :]:
            post.attributes = {**(post.attributes or {}), NOTE: word("clips.fewer")}
            missing.append(str(post.id))
        db.session.flush()
        details = {"plan_id": str(plan_id), "attached": attached, "missing": missing}
        audit(
            company_id,
            CLIPS_ATTACHED,
            actor=actor,
            target_type="social_plan",
            target_id=plan_id,
            details=details,
        )
        emit_event(company_id, CLIPS_ATTACHED, details)
        # A post due this week gets its texts now rather than next Monday
        soon = today + timedelta(days=week.DAYS - 1)
        for post in waiting:
            if str(post.id) in attached and post.day <= soon:
                # Texts written before the clip was there speak of the talk: written again
                week.ask_texts(company_id, post, again=bool(post.texts))
    return {
        "attached": len(attached),
        "missing": len(missing),
        "headline": word("headlines.social_clips.made", count=len(attached)),
    }


def clips_headline(context: TaskContext, name: str) -> dict[str, Any]:
    part = context.parts.get("attach")
    made = dict(part.result or {}) if part is not None else {}
    if not made:
        return {"headline": word("headlines.social_clips.asked", name=name)}
    if made.get("missing"):
        headline = word(
            "headlines.social_clips.fewer", count=made["attached"], missing=made["missing"]
        )
    elif made.get("attached") == 1:
        headline = word("headlines.social_clips.made_one")
    else:
        headline = word("headlines.social_clips.made", count=made.get("attached", 0))
    return {"headline": headline, "attached": made.get("attached", 0)}


register_headline(WORKFLOW, clips_headline)
