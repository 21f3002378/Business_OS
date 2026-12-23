"""The health of the team that does the video work, for the weekly look (S45-03).

Counts only: cuts and clips with a check that failed in these days, and machine steps that wait
for a machine that can do them (D185). No order, client or file is named.
"""

from __future__ import annotations

import uuid
from datetime import date, timedelta

from sqlalchemy import func, select

from app.extensions import db
from app.models.work import Task
from app.packs.video.models import VideoClip, VideoCut
from app.services.company.companies import get_company, today_in
from app.services.company.team_health import Signal
from app.services.work.use import midnight


def read(company_id: uuid.UUID, first: date, last: date) -> list[Signal]:
    company = get_company(company_id)
    start, end = midnight(company, first), midnight(company, last + timedelta(days=1))
    checked = 0
    red = 0
    for model in (VideoCut, VideoClip):
        for (checks,) in db.session.execute(
            select(model.checks).where(
                model.company_id == company_id,
                model.updated_at >= start,
                model.updated_at < end,
            )
        ):
            if checks:
                checked += 1
                red += any(not each.get("ok", True) for each in checks)
    found = [Signal(None, "red_checks", red, checked)] if checked else []
    if last >= today_in(company):
        waiting = db.session.scalar(
            select(func.count()).where(
                Task.company_id == company_id,
                Task.part_kind == "job",
                Task.status == "ready",
                Task.status_reason.is_not(None),
            )
        )
        if waiting:
            found.append(Signal(None, "machine_waits", int(waiting), days=0))
    return found


READERS = (read,)
