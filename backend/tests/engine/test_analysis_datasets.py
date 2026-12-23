"""The datasets of the analysis (sprint 44): read-only, scoped to one company, typed."""

import re
from datetime import date
from pathlib import Path

import pytest

from app.core.task_kinds import NeedsHelp
from app.engine.catalog.paths import BACKEND_DIR
from app.engine.tools.analysis import datasets as sets
from app.extensions import db
from app.models.credits import CreditEntry
from app.services.records import ledger
from app.services.work import credits
from conftest import make_company, make_user
from shop import DAY, USER


def _income(company_id, amount, on=DAY, category="sales", **more):
    return ledger.record_income(
        company_id, amount, category=category, on=on, description="Test", actor=USER, **more
    )


def test_datasets_file_loads_and_refuses_an_unknown_kind():
    assert {"money", "ai_work", "sales", "jobs"} <= set(sets.docs())
    with pytest.raises(ValueError):
        sets.ColumnDoc(key="x", label="X", kind="colour")
    with pytest.raises(ValueError):
        sets.DatasetDoc(
            key="x",
            label="X",
            about="x",
            date="day",
            columns=[{"key": "day", "label": "Day", "kind": "list"}],
        )


def test_a_company_sees_only_its_own_rows(app, ctx, company_id):
    other = make_company(app, make_user(app, "other@example.com"), name="Other")
    _income(company_id, 10_000)
    _income(other, 99_000)
    mine = sets.read_dataset(company_id, "money")
    assert list(mine["amount"]) == [10_000]


def test_money_leaves_out_cancelled_rows_and_promises(ctx, shop):
    _income(shop.company_id, 10_000)
    ledger.record_expense(
        shop.company_id, 4_000, category="rent", on=DAY, description="Rent", actor=USER
    )
    ledger.record_receivable(
        shop.company_id,
        7_000,
        contact_id=shop.customer,
        on=DAY,
        category="sales",
        description="Owed",
        actor=USER,
    )
    frame = sets.read_dataset(shop.company_id, "money")
    assert sorted(zip(frame["direction"], frame["amount"], strict=True)) == [
        ("in", 10_000),
        ("out", 4_000),
    ]
    assert list(frame[frame["direction"] == "out"]["category"]) == ["Rent"]
    assert str(frame["amount"].dtype) == "Int64"


def test_money_names_the_customer(ctx, shop):
    _income(shop.company_id, 10_000, contact_id=shop.customer)
    assert list(sets.read_dataset(shop.company_id, "money")["customer"]) == ["Meera"]


def test_ai_work_shows_credits_never_dollars(ctx, crew, owner_id):
    member = crew.hire()
    task_id = crew.task(member)
    wallet = credits.wallet_of(owner_id)
    db.session.add(
        CreditEntry(
            wallet_id=wallet.id,
            kind="booked",
            credits=-3,
            task_id=task_id,
            company_id=crew.company_id,
            note="test",
        )
    )
    db.session.commit()
    frame = sets.read_dataset(crew.company_id, "ai_work")
    assert list(frame["credits"]) == [3.0]
    assert "cost" not in frame.columns and "dollars" not in frame.columns
    assert frame["work"].iloc[0] == "Test work"
    assert frame["post"].iloc[0].startswith(member.display_name)


def test_datasets_for_lists_only_enabled_packs(ctx, company_id):
    real = sets._sets["stock"]
    sets.register_datasets(sets.Dataset("stock", "no_such_pack", lambda *a: None))
    try:
        keys = {each.doc.key for each in sets.datasets_for(company_id)}
    finally:
        sets._sets["stock"] = real
    assert {"money", "ai_work"} <= keys
    assert "stock" not in keys


def test_a_dataset_must_be_in_the_data_file():
    with pytest.raises(ValueError):
        sets.register_datasets(sets.Dataset("no_such_dataset", None, lambda *a: None))


def test_dataset_code_never_writes():
    root = Path(BACKEND_DIR) / "app"
    files = [*(root / "engine" / "tools" / "analysis").glob("*.py"), *root.rglob("datasets.py")]
    assert files
    for path in files:
        text = path.read_text(encoding="utf8")
        assert not re.search(r"\.(add|add_all|commit|flush|merge|delete)\(", text), path
        assert not re.search(r"\b(insert|update|delete)\(", text), path


def test_too_many_rows_asks_for_a_shorter_time(ctx, company_id, monkeypatch):
    for day in range(1, 7):
        _income(company_id, 1_000, on=date(2026, 11, day))
    monkeypatch.setattr(sets, "MOST_ROWS", 5)
    with pytest.raises(NeedsHelp, match="shorter time"):
        sets.read_dataset(company_id, "money")


def test_the_period_cuts_on_the_day_column(ctx, company_id):
    _income(company_id, 1_000, on=date(2026, 11, 1))
    _income(company_id, 2_000, on=date(2026, 11, 20))
    frame = sets.read_dataset(company_id, "money", date(2026, 11, 10), date(2026, 11, 30))
    assert list(frame["amount"]) == [2_000]


def test_values_of_gives_the_most_common_first():
    import pandas as pd

    frame = pd.DataFrame({"channel": ["a", "b", "b", "c", "b", "a"]})
    assert sets.values_of(frame, "channel") == ["b", "a", "c"]
    assert sets.values_of(frame, "nothing") == []
