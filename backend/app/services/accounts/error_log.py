"""The list of what went wrong (S15-04) and the owners' reports of a problem (S15-09).

Nothing of the business goes in: no body of a request, no text, no names. A server error is the
route pattern, the status and a number to find it in the log. A report adds the page, the
browser and the owner's own words; the owner is told that these are read by the people who
run the app.
"""

from __future__ import annotations

import logging
import re
import uuid
from datetime import timedelta
from typing import Any

from sqlalchemy import func, select

from app.core.errors import AppError, ValidationFailedError
from app.core.transaction import transaction
from app.extensions import db
from app.models.auth import User
from app.models.errors import ErrorNote
from app.services.work.tasks import now_utc

logger = logging.getLogger(__name__)
MOST_A_DAY = 10
LONGEST_WORDS = 1000
KEEP_LIST = 200
# The page of the app: a path or the name of a route, without addresses, ids or a query
_PAGE = re.compile(r"[A-Za-z0-9/_\-.]{1,160}")


def note_server_error(route: str | None, status: int, request_id: str) -> None:
    """Never raises: a failing list must not hide the first failure."""
    try:
        db.session.rollback()
        with transaction():
            db.session.add(
                ErrorNote(
                    id=uuid.uuid4(),
                    kind="server",
                    route=(route or "unknown")[:160],
                    status=status,
                    request_id=request_id,
                )
            )
    except Exception:  # noqa: BLE001
        logger.exception("The error could not be written to the list")
        db.session.rollback()


def report(user_id: int, *, page: str, browser: str | None, words: str) -> ErrorNote:
    """An owner tells us about a problem. At most ten a day, so nobody can fill the list."""
    words = " ".join(words.split())
    if not words:
        raise ValidationFailedError("Write a few words about what went wrong.")
    page = page.split("?")[0].split("#")[0]
    if not _PAGE.fullmatch(page):
        page = "unknown"
    since = now_utc() - timedelta(days=1)
    sent = db.session.scalar(
        select(func.count())
        .select_from(ErrorNote)
        .where(
            ErrorNote.user_id == user_id, ErrorNote.kind == "report", ErrorNote.created_at > since
        )
    )
    if sent >= MOST_A_DAY:
        raise AppError(
            "You have sent many reports today. We read them all; please try again tomorrow.",
            code="too_many_reports",
            status=429,
        )
    with transaction():
        note = ErrorNote(
            id=uuid.uuid4(),
            kind="report",
            user_id=user_id,
            page=page,
            browser=(browser or "")[:200] or None,
            words=words[:LONGEST_WORDS],
        )
        db.session.add(note)
    return note


def latest() -> list[dict[str, Any]]:
    """For the control room only: the last ones, newest first."""
    rows = db.session.execute(
        select(ErrorNote, User.email)
        .outerjoin(User, User.id == ErrorNote.user_id)
        .order_by(ErrorNote.seq.desc())
        .limit(KEEP_LIST)
    )
    return [
        {
            "at": note.created_at.isoformat(),
            "kind": note.kind,
            "route": note.route,
            "status": note.status,
            "request_id": note.request_id,
            "page": note.page,
            "browser": note.browser,
            "words": note.words,
            "email": email,
        }
        for note, email in rows
    ]
