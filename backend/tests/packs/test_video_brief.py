"""S38-01, S38-02, S38-08: the video pack, the kinds of video, the facts of a brief."""

import pytest
from studio import USER  # noqa: F401  (the studio fixture needs it imported)

from app.engine.packs import registered_packs
from app.engine.tools.jobs import facts_reader
from app.extensions import db
from app.packs.client_work.models import OrderDetail
from app.packs.video.brief import kind_of
from app.packs.video.kinds import all_kinds, get_kind


def _order(studio, details):
    enquiry = studio.enquiry()
    db.session.add(
        OrderDetail(
            company_id=studio.company_id,
            enquiry_id=enquiry.id,
            form_key="order_video",
            form_version=2,
            details={key: {"words": str(v), "value": v} for key, v in details.items()},
            missing=[],
            questions={},
            state="complete",
            texts_hash="x",
            data_origin="entered",
        )
    )
    db.session.commit()
    return enquiry


def test_the_pack_is_registered_with_its_events():
    pack = registered_packs()["video"]
    assert "video.doubts_answered" in pack.event_types
    assert "video.brief" in pack.fact_readers


def test_every_kind_names_a_workflow_or_a_person():
    kinds = all_kinds()
    assert set(kinds) == {"talking_head", "shorts", "podcast", "story", "promo", "other"}
    assert [key for key, each in kinds.items() if each.workflow is None] == ["promo", "other"]
    assert all(each.built_in for each in kinds.values() if each.workflow)


@pytest.mark.parametrize(
    ("old", "kind"),
    [
        ("reel", "shorts"),
        ("youtube_video", "talking_head"),
        ("wedding_film", "other"),
        ("ad", "promo"),
    ],
)
def test_old_values_of_the_first_form_map_to_kinds(old, kind):
    assert get_kind(old).key == kind
    assert kind_of({"what": {"value": old}}) == kind


def test_a_message_without_a_kind_is_unknown_never_guessed():
    assert kind_of({}) == "unknown"
    assert kind_of({"kind": {"value": "wedding"}}) == "unknown"


def test_the_facts_of_a_brief(studio):
    enquiry = _order(studio, {"kind": "talking_head", "pace": "tight", "shorts_count": 3})
    facts = facts_reader("video.brief")(studio.company_id, {"enquiry_id": str(enquiry.id)})
    assert facts["kind"] == "talking_head"
    assert facts["has_workflow"] is True
    assert facts["pace"] == "tight"
    assert facts["shorts_count"] == 3
    assert "captions" not in facts


def test_a_kind_without_a_workflow_says_so(studio):
    enquiry = _order(studio, {"kind": "promo"})
    facts = facts_reader("video.brief")(studio.company_id, {"enquiry_id": str(enquiry.id)})
    assert facts["kind"] == "promo" and facts["has_workflow"] is False
