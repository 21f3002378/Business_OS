"""S16-05 and S16-08: posts that can be added, removed and added again (D124)."""

import pytest
from office import USER
from sqlalchemy import func, select

from app.core.errors import AppError
from app.extensions import db
from app.models.work import Playbook, Trigger
from app.services import posts
from app.services.playbooks import members_by_role


def test_every_post_is_listed_with_its_holder(company_id):
    listed = {post.key: post for post in posts.catalogue(company_id)}

    assert "ceo" in listed
    assert listed["ceo"].holder == "ai"


def test_remove_then_add_again_leaves_one_enabled_trigger(company_id):
    posts.remove_post(company_id, "finance_manager", actor=USER)
    assert "finance_manager" not in members_by_role(company_id)

    posts.add_ai_post(company_id, "finance_manager", name=None, actor=USER)
    posts.remove_post(company_id, "finance_manager", actor=USER)
    posts.add_ai_post(company_id, "finance_manager", name=None, actor=USER)

    keys = list(db.session.scalars(select(Trigger.key).where(Trigger.company_id == company_id)))
    assert len(keys) == len(set(keys))
    assert "finance_manager" in members_by_role(company_id)


def test_adding_a_post_twice_is_refused(company_id):
    with pytest.raises(AppError) as caught:
        posts.add_ai_post(company_id, "finance_manager", name=None, actor=USER)
    assert caught.value.status == 409


def test_a_process_waits_while_its_post_is_empty(company_id):
    posts.remove_post(company_id, "inventory_manager", actor=USER)

    waiting = db.session.scalar(
        select(func.count())
        .select_from(Playbook)
        .where(Playbook.company_id == company_id, Playbook.enabled.is_(False))
    )
    assert waiting >= 1


def test_a_person_can_hold_a_post_but_does_no_work(company_id):
    posts.remove_post(company_id, "finance_manager", actor=USER)
    posts.mark_person(company_id, "finance_manager", name="Ravi", actor=USER)

    assert "finance_manager" not in members_by_role(company_id)
    assert posts.get_post(company_id, "finance_manager").holder == "human"


def test_the_talk_offers_to_add_the_post_instead_of_a_quote(studio):
    from app.services.talk import offers_for

    head = studio.member("ceo")
    assert "quote" in {offer.key for offer in offers_for(head)}

    posts.remove_post(studio.company_id, "finance_manager", actor=USER)
    keys = {offer.key for offer in offers_for(head)}
    assert "add_post:finance_manager" in keys
    assert "quote" not in keys


def test_a_kind_of_work_without_anybody_names_the_post(company_id):
    from app.core.errors import PostMissingError
    from app.models.org import Member
    from app.services.asking import ask

    posts.remove_post(company_id, "inventory_manager", actor=USER)
    head = db.session.scalar(
        select(Member).where(Member.company_id == company_id, Member.role_key == "ceo")
    )

    with pytest.raises(PostMissingError) as caught:
        ask(company_id, head.id, "inv.stock_report", actor=USER)

    assert "Inventory Manager" in caught.value.message
    assert "Control, Team" in caught.value.message
