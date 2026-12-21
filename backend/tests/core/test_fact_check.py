"""S4-10: what a model wrote is compared with what the code calculated."""

from datetime import date
from decimal import Decimal

import pytest

from app.core.fact_check import FactBook, spoken_date
from app.core.money_words import CASH, FREE, HELD, OWED_TO_YOU, YOU_OWE


@pytest.fixture
def book() -> FactBook:
    """Two suppliers with their own totals and days, and the money of the business."""
    book = FactBook(("kg", "pcs"), alias="Supplier", names_only=True)
    first, second = book.about("Supplier A"), book.about("Supplier B")
    first.money_minor |= {2_435_740}
    first.dates |= {date(2026, 12, 18)}
    first.days |= {Decimal(5)}
    second.money_minor |= {1_609_160}
    second.dates |= {date(2026, 12, 22)}
    wax = book.about("Soy wax")
    wax.amounts |= {(Decimal("12.5"), "kg")}
    wax.percents |= {Decimal(8)}
    book.label(4_044_900, "total", "together")
    book.label(35_056_765, "left", "remain")
    book.label(1_200_000, "customer")
    book.general.days |= {Decimal(30)}
    return book


def wrong(book, text, **more):
    return book.check("text", text, longest=300, **more)


@pytest.mark.parametrize(
    "text",
    [
        "Supplier A costs ₹24,357.40 and delivers on 18 December.",
        "Supplier A costs Rs. 24,357 and delivers on 2026-12-18.",
        "Supplier B costs 16,092 rupees. It delivers on December 22, 2026.",
        "The total is ₹40,449, and ₹3,50,567.65 is left for 30 days.",
        "Together Supplier A and Supplier B cost ₹40,449.",
        "Soy wax: 12.5 kg, 8% more expensive than last time.",
        "Soy wax is 8 percent more expensive.",
        "Supplier A is fast.",
    ],
)
def test_true_sentences_pass(book, text):
    assert wrong(book, text) == []


@pytest.mark.parametrize(
    ("text", "about"),
    [
        # A wrong amount, also by a little, also when it belongs to the other one
        ("Supplier A costs ₹24,358.40.", "24,358.40"),
        ("Supplier A costs ₹16,091.60.", "16,091.60"),
        ("Supplier A costs ₹24.4 thousand.", "24400"),
        ("Supplier A costs ₹40,449.", "40,449"),
        ("Supplier A costs 24357.", "24357"),
        # An amount with the wrong label
        ("The total is ₹3,50,567.65.", "3,50,567.65"),
        ("₹40,449 is left.", "40,449"),
        ("The total is ₹3,50,567.65, and ₹40,449 is left.", "3,50,567.65"),
        # A swapped date, in each way of writing it
        ("Supplier A delivers on 22 December.", "22 December"),
        ("Supplier A delivers on Dec 22nd.", "Dec 22"),
        ("Supplier A delivers on 2026-12-22.", "2026-12-22"),
        ("Supplier A delivers on 18 December 2027.", "18 December 2027"),
        # An invented supplier
        ("Supplier C is cheaper.", "Supplier C"),
        ("We can also ask Ravi Traders.", "Ravi Traders"),
        # Percent and quantity
        ("Soy wax is 12% more expensive.", "12%"),
        ("Soy wax: 125 kg.", "125 kg"),
        ("Soy wax lasts three weeks.", "3 weeks"),
        ("I used fin_cash_check.", "tools"),
    ],
)
def test_false_sentences_are_caught(book, text, about):
    problems = wrong(book, text)

    assert problems
    assert about in " ".join(problems)


def test_a_sentence_without_a_name_is_about_the_one_before(book):
    assert wrong(book, "Supplier A is fast. It costs ₹24,357.40.") == []
    assert wrong(book, "Supplier A is fast. It costs ₹16,091.60.")
    assert wrong(book, "It costs ₹24,357.40.", about="Supplier A") == []


def test_a_long_text_is_refused(book):
    assert "too long" in book.check("why", "Fine. " * 20, longest=50)[0]


def test_every_month_is_read():
    for month in range(1, 13):
        book = FactBook()
        book.general.dates.add(date(2026, month, 3))
        assert wrong(book, f"It arrives on {spoken_date(date(2026, month, 3))}.") == []
        assert wrong(book, f"It arrives on {spoken_date(date(2026, month, 4))}.")


def test_the_plural_of_a_name_names_the_same_thing():
    book = FactBook(("pcs",))
    book.about("Soy wax").days.add(Decimal(6))
    book.about("Glass jar").days.add(Decimal(5))
    book.about("Glass jar box").days.add(Decimal(9))
    assert wrong(book, "Soy wax lasts 6 days, and glass jars last 5 days.") == []
    assert wrong(book, "Glass jar boxes last 9 days.") == []
    [problem] = wrong(book, "Glass jars last 6 days.")
    assert "Glass jar" in problem


@pytest.fixture
def spoken() -> FactBook:
    """What a talk in Hindi may be checked against: cash, what is owed, and one customer."""
    book = FactBook(("kg", "pcs"), alias=("Customer", "Person"))
    book.label(500_000, *CASH)
    book.label(1_250_000, *OWED_TO_YOU)
    book.label(200_000, *YOU_OWE)
    book.label(56_000, *HELD)
    book.label(300_000, *FREE)
    late = book.about("Customer A")
    late.money_minor.add(450_000)
    late.days.add(Decimal(12))
    late.dates.add(date(2026, 12, 20))
    return book


@pytest.mark.parametrize(
    "text",
    [
        "Aapke paas cash ₹5,000 hai.",
        "आपके पास कैश ₹5,000 है।",
        "आपके पास कैश ₹५,००० है।",
        "Cash ₹5,000 hai aur lena ₹12,500 hai.",
        "Customers se ₹12,500 lene hain, aur ₹2,000 dene hain.",
        "आपको ₹2,000 देने हैं।\nकैश में 5000 रुपये हैं।",
        "Customer A ने 12 दिन से पैसे नहीं दिए।",
        "Customer A ko baarah din ho gaye hain.",
        "Customer A ke ₹4,500 बाकी हैं, तारीख 20 दिसंबर।",
        "You owe suppliers ₹2,000.",
        "एक बात और: कैश ₹5,000 है।",
        "Customers aapko ₹12,500 dene hain, ye abhi aaye nahi.",
        "ग्राहकों से ₹12,500 आने हैं।",
        "Usme se ₹560 customers ke liye rakha hai.",
        "इसमें से ₹560 ग्राहकों के लिए रखे हैं।",
        "ग्राहकों के लिए इसमें से ₹560 रखा है।",
        "खर्च के लिए खुला पैसा ₹3,000 है।",
        "खर्च करने लायक रकम ₹3,000 है।",
        "Kharch ke liye ₹3,000 khula hai.",
        "Customers paid ₹560 ahead.",
        "Customers aapka ₹12,500 dene wale hain.",
        "Customers aap ko ₹12,500 dene hain.",
    ],
)
def test_true_sentences_in_hindi_and_hinglish_pass(spoken, text):
    assert wrong(spoken, text) == []


@pytest.mark.parametrize(
    ("text", "about"),
    [
        # A right number with the wrong name
        ("Aapke paas cash ₹12,500 hai.", "12,500"),
        ("आपके पास कैश ₹12,500 है।", "12,500"),
        ("Aapko ₹5,000 dene hain.", "5,000"),
        ("You owe ₹12,500.", "12,500"),
        ("Cash ₹5,000 hai. Lena ₹2,000 hai.", "2,000"),
        ("आपको ₹5,000 देने हैं।", "5,000"),
        # A wrong number, also written as a word
        ("Customer A ko terah din ho gaye hain.", "13"),
        ("Customer A को तेरह दिन हो गए।", "13"),
        ("कैश ₹५,५०० है।", "5,500"),
        ("Cash ₹5 hazaar aur 500 hai.", "500"),
        ("कैश ₹5 लाख है।", "500000"),
        ("Customer A की तारीख 21 दिसंबर है।", "21"),
        ("Customer B ke ₹4,500 baki hain.", "Customer B"),
    ],
)
def test_wrong_sentences_in_hindi_and_hinglish_are_caught(spoken, text, about):
    problems = wrong(spoken, text)

    assert problems and about in " ".join(problems), problems


@pytest.fixture
def shop_book() -> FactBook:
    """Cash of ₹900, ₹7,000 of it free, two customers who owe, two items and a few counts."""
    book = FactBook(("pcs",))
    book.label(90_000, *CASH)
    book.label(70_000, *FREE)
    book.label(135_000, *OWED_TO_YOU)
    book.about("Meera").money_minor.add(90_000)
    book.about("Ravi").money_minor.add(45_000)
    book.about("Glass jar").days.add(Decimal(5))
    book.about("Gift box").days.add(Decimal(6))
    book.about("Gift box").dates.add(date(2026, 12, 21))
    book.about("Glass jar").dates.add(date(2026, 12, 19))
    book.counts |= {Decimal(1), Decimal(2), Decimal(3)}
    return book


@pytest.mark.parametrize(
    "text",
    [
        "Your cash in hand is twenty thousand rupees.",
        "You have one lakh rupees in the bank.",
        "Aapke paas ek lakh rupaye cash hai.",
        "Aapke bank mein 3 crore rupaye hain.",
        "आपके पास 2 करोड़ रुपये कैश है।",
        "Free to spend: 3k.",
        "You have five rupees in cash.",
        "Meera owes you ₹450 and Ravi owes you ₹900.",
        "Meera owes you ₹450, Ravi owes you ₹900.",
        "Meera aapko ₹450 dene hain aur Ravi ₹900.",
        "Glass jar lasts 6 days, and Gift box lasts 5 days.",
        "Glass jar comes on 21 December and Gift box on 19 December.",
        "You have ₹900 free to spend in the bank.",
        "Cash ₹700 hai jisme se free ₹900 hai.",
    ],
)
def test_amounts_in_words_and_swapped_names_are_caught(shop_book, text):
    assert wrong(shop_book, text)


@pytest.mark.parametrize(
    "text",
    [
        "Your cash in hand is nine hundred rupees.",
        "Aapke paas nau sau rupaye cash hai.",
        "Meera owes you ₹900 and Ravi owes you ₹450.",
        "Meera and Ravi owe you ₹1,350.",
        "Meera, who owes ₹900, has not paid.",
        "Gift box is due on 21 December and lasts 6 days, more than Meera needs.",
        "Glass jar lasts 5 days and comes on 19 December before Meera pays.",
        "Glass jar, Gift box and 2 more are low.",
        "Glass jar lasts 5 days, and Gift box lasts 6 days.",
        "Cash ₹900 hai jisme se free ₹700 hai.",
        "You have ₹700 free to spend.",
        "Of your cash, ₹700 is free.",
        "आपके पास कैश में ₹900 हैं और खाली ₹700 है।",
    ],
)
def test_true_sentences_with_several_names_and_amounts_pass(shop_book, text):
    assert wrong(shop_book, text) == []


def test_a_learned_reason_belongs_to_its_thing(shop_book):
    reason = "Enough is already on order: 6 pcs, expected on 19 December."
    shop_book.learn(reason, year=2026, about="Wick")

    assert wrong(shop_book, "Wick is not bought: 6 pcs are expected on 19 December.") == []
    assert wrong(shop_book, "Gift box: 6 pcs are expected on 19 December.")
