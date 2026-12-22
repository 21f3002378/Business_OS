"""S20-04, S20-05: how the client pays (before, in parts, after) and the yes after each part."""

from __future__ import annotations

import pytest
from pydantic import ValidationError
from studio import USER

from app.core.errors import AppError
from app.packs.client_work import figures, jobs
from app.packs.client_work.quotes import QuoteIn


@pytest.mark.parametrize("total", [1, 99, 100_01, 50_000_01, 123_456_78, 9_999_99_99])
@pytest.mark.parametrize("way", ["before", "parts", "after"])
def test_the_parts_always_add_up_to_the_total(total, way):
    parts = figures.split(total, 5_000_000, way)
    assert sum(amount for _, amount in parts) == total
    assert all(amount > 0 for _, amount in parts)


def test_before_is_one_part_before_the_start_and_after_one_part_at_the_end():
    assert figures.split(900_000, 5_000_000, "before") == ((figures.START, 900_000),)
    assert figures.split(900_000, 5_000_000, "after") == ((figures.END, 900_000),)
    assert [key for key, _ in figures.split(900_000, 5_000_000)] == [figures.START, figures.END]
    assert [key for key, _ in figures.split(9_000_000, 5_000_000)] == [
        figures.START,
        figures.MIDDLE,
        figures.END,
    ]


def test_an_unknown_way_is_refused():
    with pytest.raises(Exception, match="before the work"):
        figures.split(1000, 5_000_000, "whenever")


def quote_in(way, parts):
    return QuoteIn(
        enquiry_id="00000000-0000-0000-0000-000000000001",
        lines=[
            {
                "item_id": "00000000-0000-0000-0000-000000000002",
                "quantity": "1",
                "price_minor": 1000,
            }
        ],
        discount_percent=0,
        total_minor=1000,
        parts=parts,
        payment_way=way,
        valid_until="2030-01-01",
        letter="x",
    )


def test_a_quote_must_be_in_the_form_of_its_way():
    quote_in("before", [{"key": "start", "amount_minor": 1000}])
    quote_in("after", [{"key": "end", "amount_minor": 1000}])
    with pytest.raises(ValidationError):
        quote_in("before", [{"key": "end", "amount_minor": 1000}])
    with pytest.raises(ValidationError):
        quote_in(
            "after", [{"key": "start", "amount_minor": 400}, {"key": "end", "amount_minor": 600}]
        )
    with pytest.raises(ValidationError):
        quote_in("parts", [{"key": "start", "amount_minor": 1000}])


def test_a_quote_paid_before_has_one_part_and_the_letter_says_so(studio):
    quote = studio.quote(payment_way="before")
    assert quote.payment_way == "before"
    parts = list(studio.parts(quote).values())
    assert [(part.key, part.amount_minor) for part in parts] == [("start", quote.total_minor)]
    assert "before the start" in quote.letter


def test_a_quote_paid_after_has_one_part_at_the_end(studio):
    quote = studio.quote(payment_way="after")
    assert [part.key for part in studio.parts(quote).values()] == ["end"]
    assert "when the work is finished" in quote.letter


def test_the_next_part_waits_for_the_clients_yes(studio):
    quote = studio.says(studio.quote())
    parts = studio.parts(quote)
    last = [part for part in parts.values() if part.key != "start"][-1]
    first_after_start = list(parts.values())[1]

    # The start is done with the client's yes to the quote
    assert parts["start"].client_ok_on is not None
    jobs.mark_part_done(studio.company_id, first_after_start.id, actor=USER)
    assert first_after_start.client_ok_on is None

    if first_after_start is not last:
        with pytest.raises(AppError) as error:
            jobs.mark_part_done(studio.company_id, last.id, actor=USER)
        assert error.value.code == "client_not_ok"
        jobs.client_said_yes(studio.company_id, first_after_start.id, actor=USER)
        jobs.mark_part_done(studio.company_id, last.id, actor=USER)
        assert last.done_on is not None


def test_the_clients_yes_comes_after_the_part_and_twice_is_once(studio, owner_id):
    owner = owner_id
    quote = studio.says(studio.quote())
    part = list(studio.parts(quote).values())[1]

    with pytest.raises(AppError) as early:
        jobs.client_said_yes(studio.company_id, part.id, actor=USER)
    assert early.value.code == "not_done"

    jobs.mark_part_done(studio.company_id, part.id, actor=USER)
    first = jobs.client_said_yes(studio.company_id, part.id, actor=USER, user_id=owner)
    day = first.client_ok_on
    again = jobs.client_said_yes(studio.company_id, part.id, actor=USER, user_id=owner)
    assert again.client_ok_on == day and again.client_ok_by == owner
