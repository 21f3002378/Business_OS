"""The book of credits (sprint 13), the riskiest part.

One wallet for each owner. Entries are only added, never changed; the balance is their sum.
The row of the wallet is the lock for everything in it. The order of locks is always the
same: the task first, then the wallet.

* ``hold`` books the price when work at the top starts, and only if there is enough.
* ``give_back_ended`` gives the price back when work ended without a result.
* ``add`` adds credits (admin) and answers the open request.
* Switched off (setting ``credits_on``): nothing is booked and nothing waits.
"""

from __future__ import annotations

import json
import uuid
from datetime import date
from pathlib import Path
from typing import Any

from flask import current_app
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert

from app.core.errors import AppError, ValidationFailedError
from app.core.task_kinds import ability_key
from app.extensions import db
from app.models.company import Company, Membership
from app.models.control import Approval
from app.models.credits import CreditEntry, CreditPrice, CreditRequest, Wallet
from app.models.work import Task
from app.services.accounts import admin_log, app_settings
from app.services.work.tasks import _send_all, now_utc

WAITING = "waiting_credits"
NOT_ENOUGH = "Waiting for credits. Ask for more, and this work starts by itself."
LOW_SHARE = 5  # low is below one fifth of what was there after the last recharge
OWNS = "owner"


def _file() -> dict[str, Any]:
    path = Path(current_app.config["CREDITS_DATA_DIR"]) / "prices.json"
    return json.loads(path.read_text(encoding="utf-8"))


def is_on() -> bool:
    return bool(app_settings.get("credits_on"))


def price_of(kind_of_work: str, day: date | None = None) -> int:
    """The price on a day: the newest row up to that day, else the file. No price: free."""
    day = day or now_utc().date()
    row = db.session.scalar(
        select(CreditPrice.credits)
        .where(CreditPrice.kind_of_work == kind_of_work, CreditPrice.valid_from <= day)
        .order_by(CreditPrice.valid_from.desc())
        .limit(1)
    )
    if row is not None:
        return row
    prices = _file()["prices"]
    # Work made of an ability costs what the ability costs, unless it has a price of its own
    return int(prices.get(kind_of_work, prices.get(ability_key(kind_of_work), 0)))


def factor_of(level: str | None) -> int:
    """How many times the price a level of the AI costs. No level, or no file entry: once."""
    return int(_file().get("levels", {}).get(level, 1)) if level else 1


def price_for(kind_of_work: str, level: str | None = None, day: date | None = None) -> int:
    """The price of this kind of work for an employee of this level, in whole credits."""
    return price_of(kind_of_work, day) * factor_of(level)


def prices(day: date | None = None) -> dict[str, int]:
    return {kind: price_of(kind, day) for kind in _file()["prices"]}


def owner_of(company_id: uuid.UUID) -> int | None:
    """The first owner of the company."""
    return db.session.scalar(
        select(Membership.user_id)
        .where(Membership.company_id == company_id, Membership.role == OWNS)
        # The ids are random: "the first" is the one who came first
        .order_by(Membership.created_at, Membership.user_id)
        .limit(1)
    )


def wallet_of(user_id: int) -> Wallet:
    """The wallet of a login. It is made, with the free credits, the first time."""
    wallet = db.session.scalar(select(Wallet).where(Wallet.user_id == user_id))
    if wallet is not None:
        return wallet
    db.session.execute(
        insert(Wallet).values(id=uuid.uuid4(), user_id=user_id).on_conflict_do_nothing()
    )
    wallet = db.session.scalars(
        select(Wallet).where(Wallet.user_id == user_id).with_for_update()
    ).one()
    start = app_settings.get("start_credits")
    if start:
        db.session.execute(
            insert(CreditEntry)
            .values(
                wallet_id=wallet.id, kind="start", credits=start, note="Free credits at the start"
            )
            .on_conflict_do_nothing()
        )
    return wallet


def _lock(user_id: int) -> Wallet:
    wallet_of(user_id)
    return db.session.scalars(
        select(Wallet)
        .where(Wallet.user_id == user_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    ).one()


def balance(wallet_id: uuid.UUID) -> int:
    return db.session.scalar(
        select(func.coalesce(func.sum(CreditEntry.credits), 0)).where(
            CreditEntry.wallet_id == wallet_id
        )
    )


def _spent_on(task_id: uuid.UUID) -> int:
    """What is booked for the task now, as a negative number or zero."""
    return db.session.scalar(
        select(func.coalesce(func.sum(CreditEntry.credits), 0)).where(
            CreditEntry.task_id == task_id, CreditEntry.kind.in_(("booked", "given_back"))
        )
    )


def hold(
    task_id: uuid.UUID,
    company_id: uuid.UUID,
    kind_of_work: str,
    parent_id: uuid.UUID | None,
    level: str | None = None,
) -> bool:
    """Called when a task is claimed, in the same transaction. False: it has to wait.

    Only work at the top costs; what colleagues do for it is included."""
    if parent_id is not None or not is_on():
        return True
    from app.services.work import budgets

    price = price_for(kind_of_work, level)
    owner = owner_of(company_id)
    if price <= 0 or owner is None:
        return True
    wallet = _lock(owner)
    if _spent_on(task_id) < 0:
        return True  # tried again: it was paid already
    from app.services.company import own_posts

    reason = None
    if not budgets.allows(company_id, price):
        reason = budgets.USED_UP
    elif balance(wallet.id) < price:
        reason = NOT_ENOUGH
    else:
        # An own post with a cap of its own waits as for an empty wallet (D310)
        reason = own_posts.cap_reason(company_id, task_id, price)
    if reason:
        db.session.execute(
            Task.__table__.update()
            .where(Task.id == task_id)
            .values(
                status=WAITING,
                status_reason=reason,
                lease_until=None,
                attempts=Task.attempts - 1,
            )
        )
        return False
    db.session.add(
        CreditEntry(
            wallet_id=wallet.id,
            kind="booked",
            credits=-price,
            task_id=task_id,
            company_id=company_id,
            note=kind_of_work,
        )
    )
    budgets.booked(company_id)
    return True


def give_back_ended() -> int:
    """Work that ended without a result gets its price back, once. Called by the tick.

    Not for work that got as far as a request to the owner: the AI did it and the owner saw it,
    also when the answer was no. One transaction for each task, in a fixed order."""
    from app.core.transaction import transaction

    ask = select(Approval.id).where(Approval.task_id == Task.id).exists()
    ids = db.session.scalars(
        select(CreditEntry.task_id)
        .join(Task, Task.id == CreditEntry.task_id)
        .where(
            CreditEntry.kind.in_(("booked", "given_back")),
            Task.status.in_(("cancelled", "failed", "needs_help")),
            ~ask,
        )
        .group_by(CreditEntry.task_id)
        .having(func.sum(CreditEntry.credits) < 0)
        .order_by(CreditEntry.task_id)
    ).all()
    db.session.commit()
    given = 0
    for task_id in ids:
        with transaction():
            # Task first, then the wallet
            task = db.session.scalars(
                select(Task).where(Task.id == task_id).with_for_update()
            ).one()
            owner = owner_of(task.company_id)
            if owner is None or task.status not in ("cancelled", "failed", "needs_help"):
                continue
            wallet = _lock(owner)
            spent = _spent_on(task_id)
            if spent < 0:
                db.session.add(
                    CreditEntry(
                        wallet_id=wallet.id,
                        kind="given_back",
                        credits=-spent,
                        task_id=task_id,
                        company_id=task.company_id,
                        note="The work ended without a result",
                    )
                )
                given += 1
    return given


def add(user_id: int, credits: int, *, note: str, request_id: str, by_id: int) -> CreditEntry:
    """An admin adds credits (or corrects with a negative number). The same request id twice is
    one entry. Answers the open request. The waiting work is woken after this commits."""
    from app.core.transaction import transaction

    if credits == 0 or abs(credits) > 10_000_000:
        raise ValidationFailedError("Write a number of credits that is not zero.")
    with transaction():
        wallet = _lock(user_id)
        again = db.session.scalar(select(CreditEntry).where(CreditEntry.request_id == request_id))
        if again is not None:
            if again.wallet_id != wallet.id:
                raise AppError("This request id was used for another owner.", status=409)
            return again
        entry = CreditEntry(
            wallet_id=wallet.id,
            kind="added" if credits > 0 else "correction",
            credits=credits,
            request_id=request_id,
            note=(note or "").strip()[:300] or None,
            by_id=by_id,
        )
        db.session.add(entry)
        db.session.flush()
        if credits > 0:
            for request in db.session.scalars(
                select(CreditRequest).where(
                    CreditRequest.wallet_id == wallet.id, CreditRequest.answered_at.is_(None)
                )
            ):
                request.answered_at = now_utc()
                request.entry_id = entry.id
        if balance(wallet.id) < 0:
            raise AppError("That would leave less than nothing.", code="below_zero", status=409)
        # In the same transaction as the entry: no credits without a line in the log
        admin_log.write(
            by_id,
            "credits.added" if credits > 0 else "credits.corrected",
            target="owner",
            target_id=user_id,
            details={"credits": entry.credits, "note": entry.note, "entry": entry.id},
        )
    wake_waiting(user_id)
    return entry


def wake_waiting(user_id: int) -> int:
    """Work that waits for credits becomes ready again, the oldest first, as far as the
    credits pay for it (work without a price always). The rest keeps waiting."""
    from app.core.transaction import transaction
    from app.services.work import budgets

    woken = []
    # What the budget of each company still allows, counted down as work is woken
    planned: dict[uuid.UUID, int] = {}
    with transaction():
        wallet = _lock(user_id)
        left = balance(wallet.id) if is_on() else None
        companies = select(Membership.company_id).where(
            Membership.user_id == user_id, Membership.role == OWNS
        )
        waiting = db.session.scalars(
            select(Task)
            .where(
                Task.status == WAITING,
                Task.company_id.in_(companies),
                Task.company_id.in_(select(Company.id).where(Company.archived_at.is_(None))),
            )
            .order_by(Task.created_at)
            .with_for_update()
        ).all()
        for task in waiting:
            price = price_of(task.type) if task.parent_id is None else 0
            if left is not None and price > left:
                continue
            if left is not None and price > 0:
                already = planned.get(task.company_id, 0)
                if not budgets.allows(task.company_id, already + price):
                    continue
                planned[task.company_id] = already + price
            if left is not None:
                left -= price
            task.status = "ready"
            task.status_reason = None
            task.updated_at = now_utc()
            woken.append(task)
        db.session.flush()
        _send_all(
            [type("Row", (), {"id": t.id, "created_by_kind": t.created_by_kind}) for t in woken]
        )
    return len(woken)


def wake_all_waiting() -> int:
    """The tick: for every owner with waiting work, wake what the credits pay for."""
    owners = db.session.scalars(
        select(func.distinct(Membership.user_id))
        .join(Task, Task.company_id == Membership.company_id)
        .where(Task.status == WAITING, Membership.role == OWNS)
    ).all()
    return sum(wake_waiting(user_id) for user_id in owners)


def request_more(user_id: int, note: str | None) -> CreditRequest:
    """ "Please add credits." One open request for each wallet; asking again keeps it."""
    from app.core.transaction import transaction

    with transaction():
        wallet = _lock(user_id)
        open_one = db.session.scalars(
            select(CreditRequest).where(
                CreditRequest.wallet_id == wallet.id, CreditRequest.answered_at.is_(None)
            )
        ).first()
        if open_one is not None:
            return open_one
        row = CreditRequest(wallet_id=wallet.id, note=(note or "").strip()[:300] or None)
        db.session.add(row)
        db.session.flush()
        return row


def has_open_request(wallet_id: uuid.UUID) -> bool:
    return (
        db.session.scalar(
            select(CreditRequest.id).where(
                CreditRequest.wallet_id == wallet_id, CreditRequest.answered_at.is_(None)
            )
        )
        is not None
    )


def entries(user_id: int, limit: int = 100) -> list[CreditEntry]:
    wallet = wallet_of(user_id)
    return list(
        db.session.scalars(
            select(CreditEntry)
            .where(CreditEntry.wallet_id == wallet.id)
            .order_by(CreditEntry.seq.desc())
            .limit(limit)
        )
    )


def last_recharge(wallet_id: uuid.UUID) -> int:
    """What was there right after the last recharge, for the warning "a fifth is left"."""
    last = db.session.scalar(
        select(CreditEntry.seq)
        .where(CreditEntry.wallet_id == wallet_id, CreditEntry.kind.in_(("start", "added")))
        .order_by(CreditEntry.seq.desc())
        .limit(1)
    )
    if last is None:
        return 0
    return db.session.scalar(
        select(func.coalesce(func.sum(CreditEntry.credits), 0)).where(
            CreditEntry.wallet_id == wallet_id, CreditEntry.seq <= last
        )
    )


def is_low(wallet_id: uuid.UUID) -> bool:
    top = last_recharge(wallet_id)
    return top > 0 and balance(wallet_id) * LOW_SHARE < top
