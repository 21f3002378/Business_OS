"""Nikhil's texts of one post: the receiver ``social.texts`` of ``ab.write.post`` (S46-08, D287).

``gather`` makes everything Nikhil reads, by code: the facts of the post (the business, what the
post shows, its title and "about" line, the goal, the platform, its tone, the contact line, the
owner's hashtags, and the price only when the owner ticked **Show the price**), the platform's
layout and never-say words, and code's own plain text in a fact the model never sees. No fact
names a client, a contact or an amount the owner did not show (D68, D288). ``keep`` puts the
texts by label into the post; a post that was skipped, posted or replaced meanwhile keeps nothing.
When the model could not write, code's plain text stands (``texts_plain``).
"""

from __future__ import annotations

import uuid
from typing import Any

from app.core.errors import ValidationFailedError
from app.core.history import Actor, audit, emit_event
from app.core.scope import scoped
from app.core.task_kinds import TaskContext
from app.core.transaction import transaction
from app.engine.abilities import write
from app.engine.abilities.lists import Line, get_plan
from app.engine.packs import enabled_packs
from app.engine.tools.receivers import Receiver
from app.extensions import db
from app.packs.social import posts as states
from app.packs.social import settings as social_settings
from app.packs.social.clips import CLIP
from app.packs.social.models import SocialPlan, SocialPost
from app.packs.social.platforms import Platform, plan_rules, platforms, said, word, words
from app.packs.social.readers import price_of
from app.packs.social.week import WRITTEN

KEY = "social.texts"
PLAN = "social_post"
READY = "social.post_ready"
# A post in one of these may get its texts
WRITABLE = ("planned", "waiting_for_clip", "written", "ready")
LANGUAGES = ("en", "hi")


def _event(context: TaskContext) -> dict[str, Any]:
    found = (context.input or {}).get("event") or {}
    return dict(found) if isinstance(found, dict) else {}


def _post_of(context: TaskContext, *, lock: bool = False) -> SocialPost | None:
    try:
        post_id = uuid.UUID(str(_event(context).get("post_id")))
    except ValueError:
        return None
    query = scoped(SocialPost, context.company_id).where(SocialPost.id == post_id)
    return db.session.scalar(query.with_for_update() if lock else query)


def _language(company_id: uuid.UUID) -> str:
    from app.services.company.companies import get_company

    wanted = str((get_company(company_id).settings or {}).get("language") or "en")
    return wanted if wanted in LANGUAGES else "en"


def _business(company_id: uuid.UUID, language: str) -> str:
    from app.services.company.companies import get_company
    from app.services.company.templates import get_template

    company = get_company(company_id)
    try:
        kind = get_template(company.template_key).name.casefold()
    except ValidationFailedError:  # an old template key: the name alone
        return company.name
    return said(words()["texts"]["business"], language, name=company.name, kind=kind)


def _goal(plan: SocialPlan | None, language: str) -> str:
    goals = list(plan.goals or []) if plan is not None else []
    if not goals:
        return ""
    first = goals[0]
    found = plan_rules().goal(str(first.get("key") or ""))
    text = str(first.get("text") or "")
    if language == "en" or found is None:
        return text
    # "Sell more of a product: <name>" keeps the product's name after the goal's words
    rest = text[len(found.en) :] if text.startswith(found.en) else ""
    return found.hi + rest


def layout_for(platform: Platform, tags: list[str]) -> list[Line]:
    """The platform's layout for the owner's hashtags: a hashtag line asks for no more than the
    owner has, and none without any."""
    lines = []
    for line in platform.layout:
        if line.tags:
            if not tags:
                continue
            fewest, most = min(line.fewest or 1, len(tags)), min(line.most or len(tags), len(tags))
            line = line.model_copy(update={"fewest": fewest, "most": most})
        lines.append(line)
    return lines


def _sentence(text: str, language: str) -> str:
    text = " ".join(str(text or "").split()).strip()
    if not text:
        return ""
    end = "\u0964" if language == "hi" and not text.isascii() else "."
    return text if text[-1] in ".!?\u0964" else text + end


def _cut(text: str, most: int | None) -> str:
    if not most or len(text) <= most:
        return text
    cut = text[: most - 1].rsplit(" ", 1)[0].rstrip(",;: ")
    return cut or text[:most]


def plain_lines(
    layout: list[Line], facts: dict[str, Any], tags: list[str], kind_word: str, language: str
) -> str:
    """Code's own text of the post, one line a label, from the facts only: the title, what it
    shows, the first sentence of "about", the contact line, the first hashtags."""
    title = str(facts.get("title") or "")
    about = write.sentences_of(str(facts.get("about") or ""))
    shows = said(words()["texts"]["shows"], language, kind=kind_word, title=title)
    rows = []
    titled = False
    for line in layout:
        if line.tags:
            value = " ".join(tags[: line.most or len(tags)])
        elif not (line.fewest_sentences or line.most_sentences) and not titled:
            value, titled = _cut(title, line.most_chars), True
        else:
            parts = [] if titled else [shows]
            parts += [_sentence(about[0], language)] if about else []
            parts += [_sentence(str(facts.get("contact_line") or ""), language)]
            parts = [each for each in parts if each]
            if titled and len(parts) < (line.fewest_sentences or 1):
                parts.insert(0, shows)
            value = _cut(" ".join(parts[: line.most_sentences or len(parts)]), line.most_chars)
        rows.append(f"{line.label}: {value}")
    return "\n".join(rows)


def given_for(company_id: uuid.UUID, post: SocialPost) -> dict[str, Any]:
    """What Nikhil reads for one post: all of it made by code (only code writes ``given``)."""
    language = _language(company_id)
    platform = platforms()[post.platform]
    settings = social_settings.get_settings(company_id) or {}
    tags = [str(each) for each in settings.get("tags") or []]
    material = dict(post.material or {})
    clip = dict((post.attributes or {}).get(CLIP) or {})
    kind = "clip" if post.new_clip else str(material.get("kind") or "video")
    kind_word = said(words()["kinds"][kind], language)
    title = str(clip.get("title") or material.get("title") or "")
    about = str(clip.get("hook") or material.get("about") or "")
    plan = db.session.scalar(scoped(SocialPlan, company_id).where(SocialPlan.id == post.plan_id))
    facts: dict[str, Any] = {
        "business": _business(company_id, language),
        "what": f"{kind_word} '{title}'",
        "title": title,
        "about": about,
        "goal": _goal(plan, language),
        "contact_line": str(settings.get("contact_line") or ""),
        "tags": " ".join(tags),
    }
    source = dict(material.get("source") or {})
    if post.show_price and source.get("type") == "item":
        try:
            item_id = uuid.UUID(str(source.get("id")))
        except ValueError:
            item_id = None
        price = price_of(company_id, item_id, set(enabled_packs(company_id))) if item_id else None
        if price:
            facts["price"] = price
    facts["platform"] = said(platform.name.model_dump(), language)
    facts["tone"] = platform.tone
    layout = layout_for(platform, tags)
    facts["label_lines"] = plain_lines(layout, facts, tags, kind_word, language)
    return {
        "facts": facts,
        "layout": [line.model_dump(exclude_none=True) for line in layout],
        "never_say": list(platform.never_say),
        "language": language,
    }


# --- The receiver ----------------------------------------------------------------------------


def gather(context: TaskContext, settings: Any) -> dict[str, Any] | None:
    """Nothing to write (no model call) for a post that is over or that has newer texts."""
    post = _post_of(context)
    if post is None or post.state not in WRITABLE:
        return None
    version = _event(context).get("version")
    if isinstance(version, int) and int((post.attributes or {}).get(WRITTEN) or 0) >= version:
        return None
    return given_for(context.company_id, post)


def _has_file(post: SocialPost) -> bool:
    source = dict((post.material or {}).get("source") or {})
    if post.new_clip:
        return post.clip_file_id is not None
    return bool(post.clip_file_id or source.get("file_ids") or source.get("link"))


def _keep(context: TaskContext, text: str, *, plain: bool, problems: list[str]) -> dict[str, Any]:
    actor = Actor(kind="member", id=str(context.member_id))
    with transaction():
        post = _post_of(context, lock=True)
        if post is None or post.state not in WRITABLE:
            return {"kept": False, "headline": word("texts.skipped")}
        given = given_for(context.company_id, post)
        plan = write._with_given(get_plan(PLAN), given)
        found, _ = write.layout_of(plan, text)
        texts = {line.label: found[line.label] for line in plan.layout if line.label in found}
        if not texts:
            texts = write.layout_of(plan, given["facts"]["label_lines"])[0]
            plain = True
        version = _event(context).get("version")
        post.texts = texts
        post.texts_plain = plain
        post.attributes = {
            **(post.attributes or {}),
            WRITTEN: version if isinstance(version, int) else 0,
        }
        if post.state == "planned":
            states.move(post, "written")
        if post.state == "written" and _has_file(post):
            states.move(post, "ready")
        details = {
            "post_id": str(post.id),
            "state": post.state,
            "plain": plain,
            "labels": list(texts),
            "problems": len(problems),
        }
        audit(
            context.company_id,
            READY,
            actor=actor,
            target_type="social_post",
            target_id=post.id,
            details=details,
        )
        emit_event(context.company_id, READY, details)
    return {"kept": True, "post_id": str(post.id), "state": post.state, "plain": plain}


def keep(context: TaskContext, settings: Any, result: dict[str, Any]) -> dict[str, Any]:
    return _keep(
        context,
        str(result.get("text") or ""),
        plain=bool(result.get("plain")),
        problems=list(result.get("problems") or []),
    )


def stopped(context: TaskContext, settings: Any, reason: str) -> None:
    """Nikhil could not write (for example the AI may not read this company yet): code's plain
    text stands, so the week's pack is never empty."""
    post = _post_of(context)
    if post is None or post.state not in WRITABLE:
        return
    plain = given_for(context.company_id, post)["facts"]["label_lines"]
    _keep(context, plain, plain=True, problems=[reason])


RECEIVER = Receiver(KEY, gather, keep, stopped)
