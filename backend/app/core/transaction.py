"""One transaction around several services.

Every service wraps its work in ``with transaction():``. Called on its own, it commits
at the end. Called by another service, it joins the outer transaction and only the
outermost one commits, so a delivery (stock, ledger, audit, events) lands whole or not
at all (plan/conventions.md, design-v3 section 6).
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager

from app.extensions import db

_DEPTH = "businessos_transaction_depth"
_BROKEN = "businessos_transaction_broken"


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
