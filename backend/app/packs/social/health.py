"""The health of the social media team, for the weekly look (S46-09): posts of last week that
nobody marked as posted, and posts whose short clip was not there by their day. Counts only; the
words are in ``catalog/company/management.json`` (``signals``)."""

from __future__ import annotations

import uuid
from datetime import date, timedelta

from sqlalchemy import func, select

from app.extensions import db
from app.packs.social.models import SocialPlan, SocialPost
from app.services.company.team_health import Signal

DEPARTMENT = "marketing"


def _count(company_id: uuid.UUID, first: date, last: date, states: tuple[str, ...]) -> int:
    return int(
        db.session.scalar(
            select(func.count())
            .select_from(SocialPost)
            .join(SocialPlan, SocialPlan.id == SocialPost.plan_id)
            .where(
                SocialPost.company_id == company_id,
                SocialPlan.state == "accepted",
                SocialPost.day >= first,
                SocialPost.day <= last,
                SocialPost.state.in_(states),
            )
        )
        or 0
    )


def read(company_id: uuid.UUID, first: date, last: date) -> list[Signal]:
    """Of the days ``first`` to ``last`` (the last 7 days, for the weekly look); a post of today
    is not late yet."""
    from app.services.company.companies import get_company, today_in

    last = min(last, today_in(get_company(company_id)) - timedelta(days=1))
    if last < first:
        return []
    found = []
    not_marked = _count(company_id, first, last, ("planned", "written", "ready"))
    if not_marked:
        found.append(Signal(DEPARTMENT, "posts_not_marked", not_marked))
    late = _count(company_id, first, last, ("waiting_for_clip",))
    if late:
        found.append(Signal(DEPARTMENT, "clips_late", late))
    return found


READERS = (read,)
