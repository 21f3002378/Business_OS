"""S6-03: the parts a company is built from are configuration, and they fit together."""

import json
import re
from itertools import product

import pytest

from app.config import BACKEND_DIR
from app.engine.catalog.paths import catalog_dir
from app.services.company.builder import Chosen, Reading, build_template, propose
from app.services.company.building_blocks import (
    BuildingBlocksError,
    building_blocks,
    load_building_blocks,
)

FILE = catalog_dir("company") / "company.json"


@pytest.fixture
def broken(tmp_path):
    """Load the file after a change."""

    def load(change):
        data = json.loads(FILE.read_text("utf-8"))
        change(data)
        (tmp_path / "company.json").write_text(json.dumps(data), "utf-8")
        return load_building_blocks(tmp_path)

    return load


def member(data: dict, key: str) -> dict:
    return next(each for each in data["members"] if each["key"] == key)


def test_the_departments_are_the_ones_the_test_businesses_use(ctx):
    kinds = json.loads((BACKEND_DIR / "evals" / "business_kinds.json").read_text("utf-8"))
    offered = [block.key for block in building_blocks().departments if not block.template_only]
    assert offered == list(kinds["departments"])


@pytest.mark.parametrize(
    ("change", "says"),
    [
        (lambda d: d["members"][1]["jobs"][0].update(role="wizard"), "wizard"),
        (lambda d: d["departments"][3].update(pack="magic"), "magic"),
        (lambda d: d["lines"][0].update(departments=["nowhere"]), "nowhere"),
        (lambda d: d["departments"][3].update(brings=["nowhere"]), "nowhere"),
        (lambda d: d["limits"][0].update(brings=["nowhere"]), "nowhere"),
        (lambda d: d["limits"][1].update(ask_for_lines=["space"]), "space"),
        (lambda d: d["workflows"][0].update(needs=["nowhere"]), "nowhere"),
        (lambda d: d["templates"][0].update(template="circus"), "circus"),
        (lambda d: d.update(builder_role="wizard"), "wizard"),
        (lambda d: d["departments"].append(d["departments"][0]), "twice"),
        (lambda d: d["departments"][0].update(colour="red"), "colour"),
        # A job with stock tools for a company without stock
        (lambda d: member(d, "inventory_manager")["jobs"][0].update(needs=[]), "needs the pack"),
        # Quotes for a company whose workflow does not bring the pack
        (lambda d: d["workflows"][1].pop("pack"), "needs the pack"),
        (lambda d: member(d, "sales_manager").update(lines=["space"]), "space"),
        (lambda d: member(d, "ceo").update(lines=["makes"]), "leads every company"),
        (lambda d: d["templates"].pop(), "last template"),
    ],
)
def test_a_wrong_file_is_refused_when_it_is_loaded(ctx, broken, change, says):
    with pytest.raises(BuildingBlocksError, match=says):
        broken(change)


@pytest.mark.parametrize("lines", [[], ["projects"], ["makes", "projects"]])
def test_every_choice_of_departments_gives_a_company_that_works(ctx, lines):
    """Each AI employee has work, everybody has a manager, and workflows find their people."""
    proposal = propose(Reading(lines=[{"key": key} for key in lines]), {}, "")
    blocks = building_blocks()
    matter = sorted({key for m in blocks.members for job in m.jobs for key in job.needs})
    others = [b.key for b in blocks.departments if b.key not in matter]
    for choice in product([True, False], repeat=len(matter) + 1):
        kept = [key for key, there in zip(matter, choice, strict=False) if there]
        kept += others if choice[-1] else []
        template = build_template(proposal, Chosen(company_name="Any", departments=kept))

        assert {m.role is not None for m in template.members if m.kind == "ai"} == {True}
        assert template.head().display_name == "Aditi"
        stock = {"inventory", "procurement"} <= set(kept)
        assert ("restock" in template.workflows) == stock
        quotes = "projects" in lines and "sales" in kept
        assert ("quote" in template.workflows) == quotes
        assert ("sales_manager" in {m.key for m in template.members}) == quotes
        assert {pack.key for pack in template.packs} == (
            {"inventory"} & set(kept)
            | ({"client_work"} if quotes else set())
            # Marketing brings the social pack (S46-01, D283)
            | ({"social"} if "marketing" in kept else set())
        )


def test_no_trade_is_named_in_the_code():
    """Names of trades are configuration (AGENTS.md)."""
    words = {
        word.casefold()
        for limit in json.loads(FILE.read_text("utf-8"))["limits"]
        for word in limit["words"]
    } - {"licence", "licences"}
    files = (
        "services/company/builder.py",
        "services/company/building_blocks.py",
        "services/work/drafts.py",
    )
    for name in (*files, "workforce/company_builder.py", "api/builder.py"):
        code = (BACKEND_DIR / "app" / name).read_text("utf-8").casefold()
        assert not [word for word in words if re.search(rf"\b{re.escape(word)}\b", code)], name
