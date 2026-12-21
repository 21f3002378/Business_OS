"""S2-05: packs plug into the core; the core never knows them."""

import ast

import pytest

from app.config import BACKEND_DIR
from app.core.key_numbers import get_key_number
from app.engine.packs import registered_packs
from app.extensions import db
from app.services.templates import load_templates
from conftest import make_company

APP_DIR = BACKEND_DIR / "app"
CORE_PARTS = ("api", "core", "engine", "gateway", "models", "runtime", "services", "worker")


def imported_modules(source: str) -> set[str]:
    modules = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            modules |= {alias.name for alias in node.names}
        elif isinstance(node, ast.ImportFrom):
            modules.add(node.module or "")
            modules |= {f"{node.module}.{alias.name}" for alias in node.names}
    return modules


def pack_imports(source: str) -> set[str]:
    return {name for name in imported_modules(source) if f"{name}.".startswith("app.packs.")}


def test_the_core_never_imports_a_pack():
    files = [path for part in CORE_PARTS for path in (APP_DIR / part).rglob("*.py")]
    assert len(files) > 20

    offenders = {
        str(path.relative_to(APP_DIR)): found
        for path in files
        if (found := pack_imports(path.read_text(encoding="utf-8")))
    }
    assert offenders == {}


def test_the_import_check_catches_every_form():
    assert pack_imports("from app.packs.inventory import stock")
    assert pack_imports("from app import packs")
    assert pack_imports("import app.packs.inventory.stock")
    assert not pack_imports("from app.engine.packs import enabled_packs")


def test_pack_tables_carry_the_packs_prefix(app):
    tables = {
        mapper.local_table.name
        for mapper in db.Model.registry.mappers
        if mapper.class_.__module__.startswith("app.packs.inventory")
    }

    assert len(tables) == 8
    assert all(name.startswith("inv_") for name in tables)


def test_templates_ask_only_for_packs_and_fields_that_exist(app):
    packs = registered_packs()
    for template in load_templates(app.config["TEMPLATES_DATA_DIR"]).values():
        used = [packs[pack.key] for pack in template.packs]
        assert [pack.version for pack in template.packs] == [pack.version for pack in used]
        record_types = {"contact"} | {kind for pack in used for kind in pack.record_types}
        assert set(template.fields) <= record_types


@pytest.mark.parametrize("path", ["items", "purchase-orders", "sales-orders"])
def test_a_company_without_the_pack_gets_404(app, owner_client, owner_id, path):
    with_pack = make_company(app, owner_id)
    without = make_company(app, owner_id, template_key="generic_business")

    assert owner_client.get(f"/api/v1/companies/{with_pack}/inventory/{path}").status_code == 200
    response = owner_client.get(f"/api/v1/companies/{without}/inventory/{path}")
    assert response.status_code == 404
    assert response.get_json()["error"]["code"] == "pack_not_used"


def test_the_pack_registers_its_key_numbers(app):
    for key in ("stock_days_left", "orders_this_week", "open_purchase_orders"):
        assert get_key_number(key) is not None
