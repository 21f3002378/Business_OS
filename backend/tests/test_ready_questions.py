"""S16-12: ready questions that fit the kind of business."""

from office import USER

from app.core.money import format_money
from app.extensions import db
from app.models.company import Company
from app.services.work.ready_answers import QUESTIONS, answer, questions_of


def company_of(company_id) -> Company:
    return db.session.get(Company, company_id)


def test_a_product_maker_asks_about_running_out(company_id):
    keys = questions_of(company_of(company_id))

    assert "running_out" in keys and "best_sellers" in keys
    assert "open_quotes" not in keys


def test_a_service_firm_has_no_best_sellers(studio):
    keys = questions_of(company_of(studio.company_id))

    assert "best_sellers" not in keys and "running_out" not in keys
    assert "open_quotes" in keys


def test_every_question_has_words_in_every_language(company_id):
    from app.core.sentences import ready_questions

    for language in ("en", "hi", "hinglish"):
        assert set(QUESTIONS) <= set(ready_questions(language))


def test_every_question_answers_in_every_language(company_id):
    company = company_of(company_id)
    for language in ("en", "hi", "hinglish"):
        for key in QUESTIONS:
            assert answer(company, key, language).lines


def test_open_quotes_match_the_records(studio):
    company = company_of(studio.company_id)
    assert answer(company, "open_quotes").lines == ["No quote is waiting for a yes."]

    quote = studio.quote()
    found = answer(company, "open_quotes").lines[0]
    assert found.startswith("1 quote is waiting for a yes")
    assert format_money(quote.total_minor, company.currency) in found


def test_what_next_says_which_post_is_missing_for_waiting_enquiries(studio):
    from app.services.company import posts
    from app.services.work.ready_answers import what_next

    studio.enquiry()
    company = company_of(studio.company_id)
    assert "without a quote" in what_next(company, "en").lines[0]
    assert "add a" not in what_next(company, "en").lines[0]

    posts.remove_post(studio.company_id, "sales_manager", actor=USER)
    line = what_next(company_of(studio.company_id), "en").lines[0]
    assert "nobody writes quotes now: add a Sales Manager under Control, Team" in line
