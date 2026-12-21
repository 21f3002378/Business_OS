"""S1-06: company templates are JSON, validated before any company uses them."""

import json

import pytest

from app.engine.catalog.paths import catalog_dir
from app.services.company.templates import CompanyTemplate, TemplateError, load_templates

TEMPLATES_DIR = catalog_dir("templates")


def product_maker_data() -> dict:
    return json.loads((TEMPLATES_DIR / "product_maker.json").read_text(encoding="utf-8"))


def test_every_template_file_is_valid():
    templates = load_templates(TEMPLATES_DIR)

    assert set(templates) == {"product_maker", "generic_business", "service_firm", "software_firm"}


@pytest.mark.parametrize(
    "key", ["product_maker", "generic_business", "service_firm", "software_firm"]
)
def test_each_template_has_exactly_one_head(key):
    template = load_templates(TEMPLATES_DIR)[key]

    heads = [member for member in template.members if member.reports_to is None]
    assert len(heads) == 1
    assert heads[0].title == "CEO" and heads[0].kind == "ai"


def test_product_maker_is_the_candle_style_business():
    template = load_templates(TEMPLATES_DIR)["product_maker"]

    titles = {member.title: member.kind for member in template.members}
    assert titles == {
        "CEO": "ai",
        "Inventory Manager": "ai",
        "Procurement Manager": "ai",
        "Sales Manager": "ai",
        "Finance Manager": "ai",
        "Production Lead": "human",
    }
    assert [pack.key for pack in template.packs] == ["inventory"]
    assert template.defaults.currency == "INR"
    assert template.defaults.timezone == "Asia/Kolkata"


def _break(mutate) -> dict:
    data = product_maker_data()
    mutate(data)
    return data


def _member(data: dict, key: str) -> dict:
    return next(member for member in data["members"] if member["key"] == key)


BROKEN = {
    "two heads": (
        lambda d: _member(d, "sales_manager").update(reports_to=None),
        "exactly one head",
    ),
    "unknown department": (
        lambda d: _member(d, "sales_manager").update(department="marketing"),
        "unknown department",
    ),
    "unknown manager": (
        lambda d: _member(d, "sales_manager").update(reports_to="cfo"),
        "unknown member",
    ),
    "reporting cycle": (
        lambda d: (
            _member(d, "ceo").update(reports_to="sales_manager"),
            _member(d, "finance_manager").update(reports_to=None),
        ),
        "cycle",
    ),
    "department cycle": (
        lambda d: (
            d["departments"][1].update(parent="production"),
            d["departments"][3].update(parent="inventory"),
        ),
        "cycle",
    ),
    "unknown department parent": (
        lambda d: d["departments"][1].update(parent="nowhere"),
        "unknown parent",
    ),
    "duplicate member key": (
        lambda d: d["members"].append(dict(_member(d, "sales_manager"))),
        "used twice",
    ),
    "unknown time zone": (
        lambda d: d["defaults"].update(timezone="Mars/Olympus"),
        "unknown time zone",
    ),
    "lowercase currency": (
        lambda d: d["defaults"].update(currency="inr"),
        "currency",
    ),
    "unexpected field": (
        lambda d: d.update(prompt="free text the owner wrote"),
        "prompt",
    ),
}


@pytest.mark.parametrize("case", list(BROKEN))
def test_broken_templates_are_refused(case):
    mutate, message = BROKEN[case]

    with pytest.raises(ValueError, match=message):
        CompanyTemplate.model_validate(_break(mutate))


def test_the_file_name_must_match_the_key(tmp_path):
    (tmp_path / "candles.json").write_text(json.dumps(product_maker_data()), encoding="utf-8")

    with pytest.raises(TemplateError, match="must match the file name"):
        load_templates(tmp_path)


def test_an_empty_template_folder_is_an_error(tmp_path):
    with pytest.raises(TemplateError, match="no company templates"):
        load_templates(tmp_path)


def test_parents_and_managers_come_first():
    template = load_templates(TEMPLATES_DIR)["product_maker"]

    ordered = [member.key for member in template.members_managers_first()]
    assert ordered[0] == "ceo"
