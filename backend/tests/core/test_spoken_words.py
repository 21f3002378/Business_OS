"""S8-02, S8-06: Hindi and Hinglish words and numbers, as people write and speak them."""

import pytest

from app.core.spoken_numbers import in_digits
from app.core.words import list_words, says, sound_of, speaks_of, words_of


@pytest.mark.parametrize(
    ("said", "digits"),
    [
        ("saat page ki website", "7 page ki website"),
        ("सात पेज की वेबसाइट", "7 पेज की वेबसाइट"),
        ("das percent kam karo", "10 percent kam karo"),
        ("दस प्रतिशत कम करो", "10 प्रतिशत कम करो"),
        ("पाँच हज़ार", "5000"),
        ("पचास हजार रुपये", "50000 रुपये"),
        ("paanch sau brochure", "500 brochure"),
        ("do sau pachaas brochure", "250 brochure"),
        ("dhai hazaar", "2500"),
        ("डेढ़ लाख", "150000"),
        ("saade teen kilo", "3.5 kilo"),
        ("twenty-five pages", "25 pages"),
        ("two hundred and 5", "200 and 5"),
        ("5 hazaar", "5000"),
        ("1,20,000.50 rupees", "120000.5 rupees"),
        ("३ महीने", "3 महीने"),
        # Two numbers stay two numbers
        ("ek do din", "1 2 din"),
        ("100 50", "100 50"),
        ("do ya teen page", "2 ya 3 page"),
        ("meri do sahayika hain", "meri 2 sahayika hain"),
    ],
)
def test_numbers_in_words_become_digits(said, digits):
    assert in_digits(said) == digits


@pytest.mark.parametrize(
    "said",
    [
        "logo hata do",
        "लोगो हटा दो",
        "logo hata do aur kuch nahi",
        "do you make logos",
        "quote do. logo bhi",
    ],
)
def test_the_do_of_a_request_is_not_two(said):
    assert "2" not in in_digits(said)


def test_hindi_words_stay_whole():
    assert list_words("मोम खत्म हो जाता है।") == ["मोम", "खत्म", "हो", "जाता", "है"]
    assert says("बच्चे|बच्चों", "मैं बच्चों को सिखाती हूँ।")
    assert not says("बच्च", "मैं बच्चों को सिखाती हूँ।")
    assert words_of("मोमबत्ती के 12 डिब्बे") == {"मोमबत्ती"} | words_of("डिब्बे")


@pytest.mark.parametrize(
    ("name", "text"),
    [
        ("Soy wax", "वैक्स आधा कर दो"),
        ("Logo", "लोगो हटा दो"),
        ("Glass jar", "ग्लास जार मत लो"),
        ("Brochure", "ब्रोशर दो सौ कर दो"),
        ("Boxes", "only half the box"),
    ],
)
def test_an_english_name_is_found_in_hindi_letters(name, text):
    assert speaks_of(name, text)


@pytest.mark.parametrize(
    ("name", "text"),
    [("Soy wax", "जार आधा कर दो"), ("Logo", "वेबसाइट हटा दो"), ("Wick", "half the wax")],
)
def test_another_thing_is_not_taken_for_it(name, text):
    assert not speaks_of(name, text)


def test_the_sound_of_a_word_is_rough():
    assert sound_of("वैक्स") == sound_of("wax") == "vks"


def test_shortened_cuts_at_a_space():
    from app.core.words import shortened

    assert shortened("Sells  clay pots", 30) == "Sells clay pots"
    assert shortened("Sells clay pots in the market", 18) == "Sells clay pots…"
    assert len(shortened("x" * 50, 10)) == 10
