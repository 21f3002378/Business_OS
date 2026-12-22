"""S2-18: rules that hold for every table and every service (plan/conventions.md)."""

import re
from decimal import Decimal
from pathlib import Path

from sqlalchemy import select

import app as app_package
from app.core.history import Actor
from app.extensions import db
from app.packs.inventory.models import Item, RecipeLine, StockMovement
from app.scenarios.loader import load_scenario
from app.scenarios.spec import load_spec

APP_DIR = Path(app_package.__file__).parent

# The one exception (decision D102): a talk and its notes are private and no business record,
# so the owner who deletes them really removes the words
MAY_DELETE = {
    "api/talk.py: @bp.delete(BASE)",
    'api/talk.py: @bp.delete(f"{BASE}/notes/<uuid:note_id>")',
    "services/talk/talk.py: delete(TalkMessage)",
    "services/talk/talk.py: db.session.delete(note)",
    "packs/client_work/pieces.py: db.session.delete(piece)",
    # A login is access, not a record: taking it away must work at once (sprint 12)
    "services/company/people.py: delete(Membership).where(",
    # The owner may take away all the data of their company (sprint 15, S15-05)
    "services/accounts/data_delete.py: "
    "db.session.execute(delete(table).where(table.c.company_id == company_id))",
    "services/accounts/data_delete.py: "
    "db.session.execute(delete(Company).where(Company.id == company_id))",
    # A file the owner deletes is really gone, with the text taken out of it (sprint 28, D145)
    'api/files.py: @bp.delete(f"{BASE}/<uuid:file_id>")',
    'api/media.py: @bp.delete(f"{BASE}/elevenlabs-consent")',
    "services/records/files.py: delete(pieces).where(pieces.company_id == company_id, "
    "pieces.file_id == file_id)",
    "services/records/files.py: "
    "db.session.execute(delete(kept).where(kept.company_id == company_id, kept.id == file_id))",
    # Big video files of a client are copies and are deleted by their time (sprint 37, D185):
    # each deletion is audited and the owner is warned a week before
    "engine/tools/media/store.py: db.session.delete(media)",
}

# Logins belong to a person, who may have several companies
NOT_COMPANY_DATA = {"user", "role", "roles_users", "companies", "invitations"}
NOT_COMPANY_DATA |= {
    # The computers that run media workers serve every company (sprint 37)
    "media_machines",
    "wallets",
    "credit_entries",
    "credit_prices",
    "credit_requests",
    "app_settings",
    "admin_log",
    "errors",
    "push_subscriptions",
}


def test_every_table_with_business_data_belongs_to_one_company(app):
    loose, optional, unindexed = [], [], []
    for table in db.metadata.sorted_tables:
        if table.name in NOT_COMPANY_DATA:
            continue
        column = table.columns.get("company_id")
        if column is None:
            loose.append(table.name)
            continue
        if column.nullable or not any(
            key.target_fullname == "companies.id" for key in column.foreign_keys
        ):
            optional.append(table.name)
        starts_index = any(index.columns[0].name == "company_id" for index in table.indexes)
        starts_key = any(
            list(key.columns)[0].name == "company_id"
            for key in table.constraints
            if getattr(key, "columns", None) and len(key.columns)
        )
        if not (starts_index or starts_key or column.index):
            unindexed.append(table.name)
    assert (loose, optional, unindexed) == ([], [], [])


def test_no_code_deletes_records():
    """Records are cancelled, paused or archived, never removed."""
    deletes = re.compile(r"session\.delete\(|\.delete\(\)|\bdelete\(|DELETE FROM", re.IGNORECASE)
    found = {
        f"{path.relative_to(APP_DIR).as_posix()}: {line.strip()}"
        for path in sorted(APP_DIR.rglob("*.py"))
        for line in path.read_text(encoding="utf-8").splitlines()
        if deletes.search(line)
    }
    assert found == MAY_DELETE


def test_grams_in_recipes_and_kilograms_in_stock_agree_over_a_whole_run(ctx, owner_id):
    """Every batch of a simulated month used exactly the grams its recipe says."""
    loaded = load_scenario(owner_id, "candle_studio", actor=Actor.system(), days=25, seed=7)
    spec, _ = load_spec("candle_studio")
    items = {
        item.id: item
        for item in db.session.scalars(select(Item).where(Item.company_id == loaded.company.id))
    }
    wax = next(item for item in items.values() if item.name == "Soy wax")
    assert wax.unit == "kg"

    grams = {
        product.name: Decimal(part.quantity)
        for product in spec.products
        for part in product.recipe
        if part.material == "soy_wax" and part.unit == "g"
    }
    in_recipes = db.session.scalars(select(RecipeLine).where(RecipeLine.material_id == wax.id))
    assert {items[line.product_id].name: line.quantity * 1000 for line in in_recipes} == grams

    made = db.session.scalars(
        select(StockMovement).where(StockMovement.reason == "production")
    ).all()
    expected = sum(grams[items[m.item_id].name] * m.quantity for m in made if m.quantity > 0)
    used = -sum(m.quantity for m in made if m.item_id == wax.id)
    assert used > 0
    assert used * 1000 == expected


def test_no_pandas_outside_the_analysis():
    """pandas is heavy: only the analysis code and the datasets of the packs import it, so a web
    request that does not analyse never loads it (sprint 44)."""
    here = Path(__file__).resolve().parents[2] / "app"
    allowed = here / "engine" / "tools" / "analysis"
    found = []
    for path in here.rglob("*.py"):
        if path.name == "datasets.py" or allowed in path.parents:
            continue
        text = path.read_text(encoding="utf8")
        if re.search(r"^\s*(import pandas|from pandas)", text, re.MULTILINE):
            found.append(str(path.relative_to(here)))
    assert not found, f"pandas is imported outside the analysis: {found}"
