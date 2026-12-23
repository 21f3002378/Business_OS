"""S47-04: your own version of a workflow (D302)."""

from __future__ import annotations

from datetime import timedelta
from types import SimpleNamespace

import pytest
from pydantic import ValidationError
from sqlalchemy import func, select
from studio import USER

from app.core.errors import AppError
from app.core.history import Actor
from app.engine import workflows
from app.engine.catalog.paths import catalog_file
from app.engine.catalog.workflow_doc import Changeable, WorkflowDoc, WorkStep
from app.engine.catalog.workflow_files import install_workflow
from app.extensions import db
from app.models.definitions import Definition
from app.models.history import AuditEntry
from app.packs.client_work import following_up
from app.packs.client_work.models import Quote
from app.services.company import definitions, management, own_workflows
from app.services.company.companies import get_company


def _doc(key: str) -> WorkflowDoc:
    return WorkflowDoc.model_validate_json(
        catalog_file("workflows", f"{key}.json").read_text("utf-8")
    )


def _count() -> int:
    return db.session.scalar(select(func.count()).select_from(Definition))


@pytest.mark.parametrize(
    ("values", "says"),
    [
        ({"settings": {"follow_up_after_days": 61}}, "Choose a number from 1 to 60."),
        ({"settings": {"follow_up_after_days": 0}}, "Choose a number from 1 to 60."),
        ({"settings": {"valid_days": 4}}, "Choose a number from 5 to 90."),
        ({"settings": {"half_and_half_up_to_minor": 1}}, "An amount cannot be changed here."),
        ({"settings": {"colour": 3}}, "Colour cannot be changed."),
        ({"settings": {"valid_days": True}}, "valid integer"),
        ({"settings": {"valid_days": "10"}}, "valid integer"),
        ({"rename": "x"}, "Extra inputs"),
    ],
    ids=["61 days", "0 days", "4 valid days", "an amount", "unknown", "a yes", "a text", "extra"],
)
def test_a_setting_outside_its_bounds_or_an_amount_is_refused(studio, values, says):
    with pytest.raises(AppError) as refused:
        own_workflows.save_version(studio.company_id, "quote", values, actor=USER)
    assert says in refused.value.message
    db.session.rollback()
    assert _count() == 0


def test_an_amount_is_never_a_setting_that_may_change():
    with pytest.raises(ValidationError):
        Changeable(key="up_to_minor", label="Up to", unit="count", lowest=1, highest=9, default=2)
    with pytest.raises(ValidationError):
        Changeable(key="days", label="Days", unit="days", lowest=1, highest=9, default=20)


def test_only_an_optional_step_can_be_switched_off_and_the_run_skips_it(studio, monkeypatch):
    with pytest.raises(AppError) as refused:
        own_workflows.save_version(studio.company_id, "quote", {"off": ["read"]}, actor=USER)
    assert "only a step that may be left out" in refused.value.message
    with pytest.raises(ValidationError):
        WorkStep(key="x", role="ceo", task_type="cw.quote", off=True)

    install_workflow(
        get_company(studio.company_id),
        _doc("video_talking_head"),
        actor=Actor.system(),
        data_origin="entered",
    )
    db.session.commit()
    row = own_workflows.save_version(
        studio.company_id, "video_talking_head", {"off": ["thumb_pick"]}, actor=USER
    )
    off = {step["key"]: step.get("off") for step in row.body["steps"] if "off" in step}
    assert off["thumb_pick"] is True and not any(v for k, v in off.items() if k != "thumb_pick")
    card = own_workflows.card_of(studio.company_id, "video_talking_head")
    assert card["switchable"] == ["thumb_pick"]
    assert next(s for s in card["steps"] if s["key"] == "thumb_pick")["line"].endswith(
        "(switched off)"
    )
    assert definitions.history(studio.company_id, "workflow", "video_talking_head")[0][
        "change"
    ] == ["Step switched off: Thumbnail."]

    # The run skips a step that is off, as a step whose post is missing
    doc = WorkflowDoc.model_validate(
        {
            "key": "try",
            "version": 1,
            "title": "Try",
            "lead": {"role": "ceo", "task_type": "cw.quote"},
            "steps": [
                {
                    "key": "read",
                    "role": "sales_manager",
                    "task_type": "cw.read_enquiry",
                    "optional": True,
                    "off": True,
                },
                {"key": "client", "role": "finance_manager", "task_type": "cw.client_check"},
            ],
        }
    )
    monkeypatch.setattr(workflows, "run_doc", lambda company_id, run_id: doc)
    context = SimpleNamespace(company_id=studio.company_id, workflow_run_id=None, round=1, input={})
    read, client = workflows.next_parts(context)
    assert (read.skip, read.member_id) == (True, None)
    assert not client.skip and client.member_id == studio.member("finance_manager").id


def test_a_wait_can_be_added_and_never_removed_and_a_circle_is_refused(studio):
    row = own_workflows.save_version(
        studio.company_id, "quote", {"waits": {"draft": ["client"]}}, actor=USER
    )
    draft = next(step for step in row.body["steps"] if step["key"] == "draft")
    assert draft["after"] == ["read", "client"]
    assert definitions.history(studio.company_id, "workflow", "quote")[0]["change"] == [
        "Write quote also waits for Client check."
    ]
    card = own_workflows.card_of(studio.company_id, "quote")
    assert next(s for s in card["steps"] if s["key"] == "draft")["fixed_after"] == ["read"]

    # The owner's own wait may go again; the file's never
    own_workflows.save_version(studio.company_id, "quote", {"waits": {"draft": []}}, actor=USER)
    with pytest.raises(AppError):
        own_workflows.save_version(
            studio.company_id, "quote", {"waits": {"draft": ["read", "draft"]}}, actor=USER
        )
    with pytest.raises(AppError) as circle:
        own_workflows.save_version(
            studio.company_id, "quote", {"waits": {"read": ["draft"]}}, actor=USER
        )
    assert "circle" in circle.value.message


def test_the_new_version_is_checked_like_a_file(studio):
    body, _ = definitions.body_in_use(studio.company_id, "workflow", "quote")
    crafted = body | {
        "steps": [*body["steps"], {"kind": "job", "key": "melt", "job": "media.melt_it"}]
    }
    with pytest.raises(AppError) as refused:
        definitions.save(studio.company_id, "workflow", "quote", crafted, actor=USER)
    assert "unknown job 'media.melt_it'" in refused.value.message
    with pytest.raises(AppError):
        definitions.save(
            studio.company_id,
            "workflow",
            "quote",
            body | {"steps": [*body["steps"], {"key": "x", "role": "ceo", "task_type": "no.such"}]},
            actor=USER,
        )
    with pytest.raises(AppError):
        definitions.save(studio.company_id, "workflow", "restock", body, actor=USER)
    db.session.rollback()
    assert _count() == 0


def test_the_quote_follow_up_reads_the_new_days(studio):
    quote = studio.quote()
    assert following_up.days_of(studio.company_id) == 7
    own_workflows.save_version(
        studio.company_id, "quote", {"settings": {"follow_up_after_days": 5}}, actor=USER
    )
    db.session.commit()

    assert following_up.days_of(studio.company_id) == 5
    assert following_up.ask_after_quotes(studio.company_id, quote.quoted_on + timedelta(4)) == 0
    assert following_up.ask_after_quotes(studio.company_id, quote.quoted_on + timedelta(5)) == 1
    assert db.session.get(Quote, quote.id).followed_up_on == quote.quoted_on + timedelta(5)


def test_the_management_candidate_reads_the_bounds_from_data(studio):
    rule = next(rule for rule in management.rules() if rule.setting)
    assert rule.setting == "quote.follow_up_after_days"
    found = workflows.settings_of(studio.company_id, "quote")
    allowed, value = found["follow_up_after_days"]
    assert (allowed.lowest, allowed.highest, value) == (1, 60, 7)
    assert management._may_change("quote.follow_up_after_days")
    assert not management._may_change("quote.half_and_half_up_to_minor")
    assert not management._may_change("restock.follow_up_after_days")


def test_preview_saves_nothing(studio):
    before = db.session.scalar(select(func.count()).select_from(AuditEntry))
    seen = own_workflows.preview(
        studio.company_id, "quote", {"settings": {"follow_up_after_days": 5, "valid_days": 20}}
    )
    assert seen == {
        "lines": [
            "A quote is valid for: 20 instead of 15.",
            "Follow up after: 5 instead of 7.",
        ],
        "problems": [],
    }
    assert own_workflows.preview(studio.company_id, "quote", {"settings": {"valid_days": 99}})[
        "problems"
    ] == ["Choose a number from 5 to 90."]
    assert own_workflows.preview(studio.company_id, "quote", {})["problems"] == ["Nothing changed."]
    hindi = own_workflows.preview(
        studio.company_id, "quote", {"settings": {"follow_up_after_days": 5}}, "hi"
    )
    assert hindi["lines"] == ["इतने दिन बाद याद दिलाएँ: 7 की जगह 5।"]
    db.session.rollback()
    assert _count() == 0
    assert db.session.scalar(select(func.count()).select_from(AuditEntry)) == before


def test_the_card_says_the_workflow_in_plain_words(studio):
    card = own_workflows.card_of(studio.company_id, "quote")

    assert (card["title"], card["version"], card["label"]) == ("Quote", 1, "Version 1, as it came")
    assert [s["number"] for s in card["steps"]] == [1, 1, 2]
    assert [s["key"] for s in card["steps"]] == ["read", "client", "draft"]
    assert card["lead"].startswith("3. ")
    assert {s["key"]: s["value"] for s in card["settings"]} == {
        "follow_up_after_days": 7,
        "valid_days": 15,
    }
    own_workflows.save_version(
        studio.company_id, "quote", {"settings": {"valid_days": 30}}, actor=USER
    )
    assert own_workflows.card_of(studio.company_id, "quote")["label"] == "Version 2, yours"
