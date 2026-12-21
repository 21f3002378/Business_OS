"""S36-05: the registry of jobs, readers of facts and makers of subjects."""

import uuid

import pytest

from app.engine import packs
from app.engine.tools import jobs


@pytest.fixture(autouse=True)
def clean(monkeypatch):
    for name in ("_jobs", "_facts", "_makers"):
        monkeypatch.setattr(jobs, name, dict(getattr(jobs, name)))


def work(company_id, task_id, settings):
    return {"done": True}


def test_a_job_is_found_by_its_key():
    job = jobs.register_job("fake_cut", queue="background", run=work, needs=("cut",))

    assert jobs.get_job("fake_cut") == job
    assert "fake_cut" in jobs.job_keys()
    assert jobs.get_job("nothing") is None


def test_a_job_on_a_queue_that_does_not_exist_is_refused():
    with pytest.raises(ValueError, match="queue"):
        jobs.register_job("fake_cut", queue="nowhere", run=work)


def test_two_different_jobs_cannot_share_a_key_but_the_same_one_can_be_registered_again():
    jobs.register_job("fake_cut", queue="background", run=work)
    jobs.register_job("fake_cut", queue="background", run=work)

    with pytest.raises(ValueError, match="Two different jobs"):
        jobs.register_job("fake_cut", queue="interactive", run=work)


def test_facts_and_makers_are_found_by_their_key():
    jobs.register_facts("f", lambda company_id, subject: {"long": True})
    jobs.register_subject_maker("m", lambda *a: {"order_id": "1"})

    assert jobs.facts_reader("f")(uuid.uuid4(), {}) == {"long": True}
    assert jobs.subject_maker("m")() == {"order_id": "1"}
    assert jobs.facts_keys() >= {"f"}
    assert jobs.maker_keys() >= {"m"}


def test_a_job_runs_only_for_a_company_that_uses_its_pack(monkeypatch):
    open_to_all = jobs.register_job("a", queue="background", run=work)
    mine = jobs.register_job("b", queue="background", run=work, pack="video")
    monkeypatch.setattr(packs, "enabled_packs", lambda company_id: ["inventory"])
    company = uuid.uuid4()

    assert jobs.may_run(open_to_all, company)
    assert not jobs.may_run(mine, company)

    monkeypatch.setattr(packs, "enabled_packs", lambda company_id: ["video"])
    assert jobs.may_run(mine, company)


def test_a_pack_registers_what_it_brings():
    job = jobs.Job("pack_job", "background", work)
    pack = packs.Pack(
        key="fake_pack",
        version=1,
        jobs=(job,),
        fact_readers={"pack_facts": lambda company_id, subject: {}},
        subject_makers={"pack_maker": lambda *a: {}},
    )
    before = dict(packs._packs)
    try:
        packs.register_pack(pack)
        assert jobs.get_job("pack_job").pack == "fake_pack"
        assert "pack_facts" in jobs.facts_keys()
        assert "pack_maker" in jobs.maker_keys()
    finally:
        packs._packs.clear()
        packs._packs.update(before)
