"""One transaction around several services.

Every service wraps its work in ``with transaction():``. Called on its own, it commits
at the end. Called by another service, it joins the outer transaction and only the
outermost one commits, so a delivery (stock, ledger, audit, events) lands whole or not
at all (plan/conventions.md, design-v3 section 6).

``after_commit`` adds something to do once that has happened, such as sending a job.
"""

from __future__ import annotations

import logging
from collections.abc import Callable, Iterator
from contextlib import contextmanager

from sqlalchemy import text

from app.extensions import db

_DEPTH = "businessos_transaction_depth"
_BROKEN = "businessos_transaction_broken"
_AFTER = "businessos_transaction_after"

logger = logging.getLogger(__name__)


@contextmanager
def transaction() -> Iterator[None]:
    info = db.session().info
    if info.get(_DEPTH, 0):
        info[_DEPTH] += 1
        try:
            yield
        except BaseException:
            # Even if the caller catches this, the half-done work must not be committed
            info[_BROKEN] = True
            raise
        finally:
            info[_DEPTH] -= 1
        return

    info[_DEPTH] = 1
    info[_BROKEN] = False
    info[_AFTER] = []
    try:
        yield
        if info[_BROKEN]:
            raise RuntimeError("A step inside this transaction failed, so nothing was saved.")
        db.session.commit()
    except BaseException:
        db.session.rollback()
        raise
    finally:
        info[_DEPTH] = 0
        callbacks = info.pop(_AFTER)
    # Only reached after a commit; a rolled-back change sends nothing
    _run(callbacks)


@contextmanager
def read_only() -> Iterator[None]:
    """Whatever runs inside can change nothing: PostgreSQL itself refuses a write.

    For looking things up on behalf of a model. What is open is ended first, so call it
    with nothing unsaved.
    """
    info = db.session().info
    if info.get(_DEPTH, 0):
        raise RuntimeError("read_only() cannot stand inside a transaction().")
    db.session.rollback()
    db.session.execute(text("SET TRANSACTION READ ONLY"))
    # A transaction() inside joins this one, and so can never commit it
    info[_DEPTH], info[_BROKEN], info[_AFTER] = 1, False, []
    try:
        yield
    finally:
        info[_DEPTH] = 0
        info.pop(_AFTER)
        db.session.rollback()


def after_commit(callback: Callable[[], None]) -> None:
    """Run ``callback`` once the outermost transaction has committed.

    Only for messages that may be lost: the change itself is already saved, so a failure
    is logged and the remaining callbacks are left to the reconciler.
    """
    info = db.session().info
    if not info.get(_DEPTH, 0):
        raise RuntimeError("after_commit() needs a surrounding transaction().")
    info[_AFTER].append(callback)


def pending[T: Callable[[], None]](kind: type[T]) -> T | None:
    """The one callback of this kind for the current transaction, made when it is first needed.

    None outside of a transaction. It must not raise: the callbacks after it would not run.
    """
    info = db.session().info
    if not info.get(_DEPTH, 0):
        return None
    for callback in info[_AFTER]:
        if isinstance(callback, kind):
            return callback
    info[_AFTER].append(callback := kind())
    return callback


def _run(callbacks: list[Callable[[], None]]) -> None:
    for done, callback in enumerate(callbacks):
        try:
            callback()
        except Exception as error:
            logger.warning(
                "%d of %d messages not sent after the commit (%s); the tick sends them later",
                len(callbacks) - done,
                len(callbacks),
                type(error).__name__,
            )
            return
