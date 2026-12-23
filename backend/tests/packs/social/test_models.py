"""S46-03: the social pack's tables. A post's state moves forward only; nothing is deleted."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from app.extensions import db
from app.packs.social import posts
from app.packs.social.models import POST_STATES, SocialPlan, SocialPost

SOCIAL = Path(__file__).resolve().parents[3] / "app" / "packs" / "social"


def test_states_move_only_forward():
    assert set(posts.STEPS) == set(POST_STATES)
    # The order of the states: no step leads back to an earlier one
    order = ["proposed", "waiting_for_clip", "planned", "written", "ready", "posted"]
    for before, steps in posts.STEPS.items():
        for after in steps:
            if before in order and after in order:
                assert order.index(after) > order.index(before), (before, after)
    for over in ("skipped", "posted", "outdated"):
        assert posts.STEPS[over] == () and over not in posts.OPEN

    post = SocialPost(state="proposed")
    posts.move(post, "planned")
    posts.move(post, "planned")  # the same state again changes nothing
    posts.move(post, "written")
    with pytest.raises(posts.StateError, match="cannot become planned") as raised:
        posts.move(post, "planned")
    assert raised.value.status == 409
    posts.move(post, "posted")
    for after in POST_STATES:
        if after != "posted":
            with pytest.raises(posts.StateError):
                posts.move(post, after)


def test_no_row_is_ever_deleted():
    """The rule test covers the whole app; here the pack's own files, so a failure says where."""
    deletes = re.compile(r"session\.delete\(|\.delete\(\)|\bdelete\(|DELETE FROM", re.IGNORECASE)
    found = [
        f"{path.name}:{number}"
        for path in sorted(SOCIAL.rglob("*.py"))
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1)
        if deletes.search(line)
    ]
    assert found == []


def test_every_table_is_company_scoped_with_its_index(app):
    for model in (SocialPlan, SocialPost):
        table = model.__table__
        column = table.columns["company_id"]
        assert not column.nullable
        assert any(key.target_fullname == "companies.id" for key in column.foreign_keys)
        firsts = {index.columns[0].name for index in table.indexes}
        assert "company_id" in firsts, table.name
    indexes = {tuple(each.name for each in index.columns) for index in SocialPost.__table__.indexes}
    assert {("company_id", "created_at"), ("company_id", "day"), ("company_id", "state")} <= indexes
    assert db.metadata.tables["social_plans"] is SocialPlan.__table__
