"""S5-02: the list of work that can be hired for is configuration, and it is checked."""

import json
import shutil

import pytest

from app.engine.catalog.paths import catalog_dir
from app.services.company.job_offers import (
    HiringDataError,
    hiring_data,
    load_hiring_data,
    offers_for,
)

FOLDER = catalog_dir("hiring")


def test_the_files_of_the_app_are_valid(ctx):
    data = hiring_data()

    assert [offer.key for offer in data.offers] == [
        "stock_report",
        "payment_reminders",
        "money_report",
    ]
    assert len(data.refusals) == 5
    assert len(data.names) == 30


def test_stock_work_needs_the_inventory_pack(ctx):
    assert "stock_report" in [offer.key for offer in offers_for({"inventory"})]
    assert [offer.key for offer in offers_for(set())] == ["payment_reminders", "money_report"]


def changed(tmp_path, change):
    folder = tmp_path / "hiring"
    shutil.copytree(FOLDER, folder)
    work = json.loads((folder / "work.json").read_text("utf-8"))
    change(work["offers"])
    (folder / "work.json").write_text(json.dumps(work), "utf-8")
    return folder


@pytest.mark.parametrize(
    ("change", "message"),
    [
        (lambda o: o[1]["tools"].append("send_money"), "unknown tool 'send_money'"),
        (lambda o: o[1]["task_type"].update(key="fin.magic"), "unknown work 'fin.magic'"),
        (lambda o: o[0].update(pack="rockets"), "unknown pack 'rockets'"),
        (lambda o: o[0].pop("pack"), "needs the pack 'inventory'"),
        (lambda o: o[1].update(key="money_report"), "'money_report' is there twice"),
        (lambda o: o[1].update(powers="all"), "powers"),
        (lambda o: o[1]["usual_time"].pop("weekday"), "a weekday belongs to weekly work"),
        (lambda o: o[2]["usual_time"].update(day_of_month=31), "day_of_month"),
    ],
)
def test_a_broken_list_is_refused_when_it_is_loaded(app, tmp_path, change, message):
    with pytest.raises(HiringDataError, match=message):
        load_hiring_data(changed(tmp_path, change))
