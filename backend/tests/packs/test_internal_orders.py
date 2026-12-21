"""S36-06: one team of the company asks another for work. No quote, no invoice, no payment."""

import uuid

import pytest
from studio import USER

from app.core.errors import AppError
from app.engine.tools.jobs import subject_maker
from app.packs.client_work.enquiries import get_enquiry, list_enquiries
from app.packs.client_work.quotes import QuoteIn, check_quote


def _make(studio, title="Photos for the new menu"):
    maker = subject_maker("internal_order")
    assert maker is not None
    subject = maker(studio.company_id, {"title": title}, {"workflow_run_id": "r1"})
    return get_enquiry(studio.company_id, uuid.UUID(subject["enquiry_id"]))


def test_the_pack_makes_an_internal_order(studio):
    enquiry = _make(studio)
    assert enquiry.internal is True
    assert enquiry.text == "Photos for the new menu"


def test_every_internal_order_uses_the_same_contact(studio):
    assert _make(studio).contact_id == _make(studio, "More photos").contact_id


def test_a_quote_for_an_internal_order_is_refused_with_a_sentence(studio):
    enquiry = _make(studio)
    wanted = QuoteIn.model_construct(enquiry_id=enquiry.id, lines=[])
    with pytest.raises(AppError) as caught:
        check_quote(studio.company_id, wanted)
    assert caught.value.code == "internal_order"
    assert "no quote" in str(caught.value)


def test_the_board_shows_the_order_as_internal(studio):
    own = _make(studio)
    outside = studio.enquiry()
    page = list_enquiries(studio.company_id)
    by_id = {each.id: each for each in page.items}
    assert by_id[own.id].internal is True
    assert by_id[outside.id].internal is False
    assert USER is not None
