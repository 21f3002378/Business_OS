"""S2-09 and S2-10: every scenario file is complete, sourced and makes sense."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest
from pydantic import ValidationError

from app.core.errors import ValidationFailedError
from app.engine.catalog.paths import catalog_dir
from app.scenarios.archetype import Archetype
from app.scenarios.base import ScenarioError
from app.scenarios.spec import ScenarioSpec, check_spec, load_spec, material_cost_minor
from app.services.company.templates import get_template

BACKEND = Path(__file__).resolve().parents[2]
ARCHETYPES = sorted((catalog_dir("scenarios") / "archetypes").glob("*.json"))
SPECS = sorted((catalog_dir("scenarios") / "specs").glob("*.json"))
RESEARCH = BACKEND.parent / "plan" / "research"


def read(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


@pytest.fixture
def archetype() -> Archetype:
    return Archetype.model_validate(read(ARCHETYPES[0]))


@pytest.fixture
def raw() -> dict:
    """The candle scenario, to break one thing at a time."""
    path = next(path for path in SPECS if path.stem == "candle_studio")
    return read(path)


def unsourced(node, where: str = "") -> list[str]:
    """Every number that has no ``source`` next to it."""
    if isinstance(node, dict):
        if "source" in node:
            return []
        return [p for key, value in node.items() for p in unsourced(value, f"{where}.{key}")]
    if isinstance(node, list):
        return [p for i, value in enumerate(node) for p in unsourced(value, f"{where}[{i}]")]
    is_number = isinstance(node, int | float) and not isinstance(node, bool)
    return [where] if is_number and where != ".version" else []


def sources(node) -> set[str]:
    if isinstance(node, dict):
        own = set(node["source"].split(", ")) if "source" in node else set()
        return own.union(*(sources(value) for value in node.values()))
    if isinstance(node, list):
        return set().union(*(sources(value) for value in node))
    return set()


# --- Archetypes (stage 1) -----------------------------------------------------------------


@pytest.mark.parametrize("path", ARCHETYPES, ids=lambda path: path.stem)
def test_every_archetype_is_valid_and_every_number_has_a_source(path):
    loaded = Archetype.model_validate(read(path))

    assert loaded.key == path.stem
    assert unsourced(read(path)) == []


def test_the_source_check_finds_a_bare_number():
    data = read(ARCHETYPES[0])
    data["supply"]["cover_days"] = 30

    assert unsourced(data) == [".supply.cover_days"]
    with pytest.raises(ValidationError):
        Archetype.model_validate(data)


@pytest.mark.parametrize("path", ARCHETYPES, ids=lambda path: path.stem)
def test_every_cited_card_exists_in_the_research(path):
    notes = "\n".join(p.read_text(encoding="utf-8") for p in RESEARCH.rglob("*.md"))

    missing = [
        card
        for card in sources(read(path)) - {"assumption"}
        if not re.search(rf"\b{re.escape(card)}\b", notes)
    ]

    assert missing == []


@pytest.mark.parametrize("path", ARCHETYPES, ids=lambda path: path.stem)
def test_every_archetype_uses_a_template_that_exists(app, path):
    with app.app_context():
        assert get_template(read(path)["template_key"])


def test_the_code_holds_no_industry_data():
    """Products, materials and people live in the JSON files, not in Python (AGENTS.md, 4)."""
    words = re.compile(r"candle|wax|wick|fragrance|kumudini", re.IGNORECASE)
    allowed = 'default="candle_studio"'  # the command's default is a file name
    found = [
        f"{path.name}:{number}"
        for folder in ("scenarios", "packs", "core", "engine", "services", "cli")
        for path in sorted((BACKEND / "app" / folder).rglob("*.py"))
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1)
        if words.search(line) and allowed not in line
    ]
    assert found == []


# --- Scenarios (stage 2) ------------------------------------------------------------------


@pytest.mark.parametrize("path", SPECS, ids=lambda path: path.stem)
def test_every_scenario_passes_its_own_checks(app, path):
    with app.app_context():
        spec, _ = load_spec(path.stem)

    assert spec.key == path.stem
    assert spec.company_name.endswith("(sample)")


def check(raw: dict, archetype: Archetype) -> ScenarioSpec:
    return check_spec(ScenarioSpec.model_validate(raw), archetype)


def test_a_recipe_with_an_unknown_material_is_refused(raw, archetype):
    raw["products"][0]["recipe"][0]["material"] = "beeswax"

    with pytest.raises(ScenarioError, match="unknown material 'beeswax'"):
        check(raw, archetype)


def test_a_product_sold_below_its_material_cost_is_refused(raw, archetype):
    raw["products"][3]["sale_price_minor"] = 10_000

    with pytest.raises(ScenarioError, match="sells for 10000 paise, but its materials cost"):
        check(raw, archetype)


def test_material_cost_uses_the_dearest_supplier(raw, archetype):
    spec = check(raw, archetype)

    # Rose jar: 0.18 kg wax at 410.00, 14 ml at 2.60, wick 4.20, jar 46.00, box 18.00, label 4.00
    assert material_cost_minor(spec, spec.products[0]) == 7380 + 3640 + 420 + 4600 + 1800 + 400


@pytest.mark.parametrize(
    "email", ["kumudini@gmail.com", "a@example.com.evil.in", "a@notexample.com", "a@b@example.com"]
)
def test_an_email_outside_example_com_is_refused(raw, email):
    raw["customers"][0]["email"] = email

    with pytest.raises(ValidationError, match="email"):
        ScenarioSpec.model_validate(raw)


@pytest.mark.parametrize(
    ("change", "message"),
    [
        (lambda s: s["suppliers"][0].update(lead_days=40), "delivery time .* is 40, outside 3"),
        (lambda s: s["marketplaces"][0].update(fee_percent=60), "the fee of .* is 60"),
        (lambda s: s.update(orders_per_day=90), "orders per day is 90, outside"),
        (lambda s: s["products"][0].update(sale_price_minor=999_999), "the price of .* is 999999"),
        (lambda s: s["customers"][8].update(pay_later_days=200), "credit time of .* is 200"),
        (lambda s: s["incidents"][2].update(percent=100), "share of payouts held is 100"),
    ],
)
def test_a_value_outside_the_archetype_range_is_refused(raw, archetype, change, message):
    change(raw)

    with pytest.raises(ScenarioError, match=message):
        check(raw, archetype)


@pytest.mark.parametrize(
    ("change", "message"),
    [
        (lambda s: s["customers"].append(s["customers"][0]), "customer 'meera' is used twice"),
        (lambda s: s["incidents"][1].update(supplier="nobody"), "unknown supplier 'nobody'"),
        (lambda s: s["customers"][7].update(channel="bazaar"), "unknown marketplace 'bazaar'"),
        (lambda s: s["expectations"]["must_exist"].append("appointments"), "both expected and"),
        (
            lambda s: [
                offers["offers"].pop(0) for offers in (s["suppliers"][0], s["suppliers"][3])
            ],
            "no supplier sells Soy wax",
        ),
    ],
)
def test_a_scenario_that_contradicts_itself_is_refused(raw, archetype, change, message):
    change(raw)

    with pytest.raises(ScenarioError, match=message):
        check(raw, archetype)


def test_a_misspelled_field_is_refused(raw):
    raw["products"][0]["sale_price"] = 100

    with pytest.raises(ValidationError, match="sale_price"):
        ScenarioSpec.model_validate(raw)


def test_the_description_does_not_give_away_the_expected_answer(raw):
    """The Company Builder reads the description; its own test must not be inside it."""
    description = raw["description"].lower()
    expected = [*raw["expectations"]["must_exist"], *raw["expectations"]["must_not_exist"]]

    assert [key for key in expected if key.replace("_", " ") in description] == []


def test_an_unknown_scenario_names_the_ones_that_exist(app):
    with app.app_context(), pytest.raises(ValidationFailedError, match="candle_studio"):
        load_spec("../../.env")


def test_the_media_code_holds_no_trade_words_of_video_work():
    """Short clips are data (kinds.json, forms, rules): the Python of the engine and of the video
    and social packs never names the trade (D194, S46-01). The keys of data (`shorts_count`,
    `shorts_editor`) do not match, because a word must stand alone."""
    words = re.compile(r"\b(reels?|footage|shorts|podcasts?|stor(?:y|ies))\b", re.IGNORECASE)
    found = [
        f"{path.name}:{number}"
        for folder in ("engine", "packs/video", "packs/social")
        for path in sorted((BACKEND / "app" / folder).rglob("*.py"))
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1)
        if words.search(line)
    ]
    assert found == []
    assert not words.search("shorts_count") and not words.search("shorts_editor")
