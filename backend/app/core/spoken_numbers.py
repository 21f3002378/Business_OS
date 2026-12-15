"""Numbers as people say and write them in English, Hindi and Hinglish, turned into digits.

"paanch sau brochure" is "500 brochure" and "दस प्रतिशत" is "10 प्रतिशत". Speech recognition
writes numbers sometimes as digits and sometimes as words. A word that is not known here stays
as it is, so it counts as no number, and the owner is asked.
"""

from __future__ import annotations

import re
from decimal import Decimal

from app.core.quantities import plain
from app.core.words import LETTER, one_spelling


def _listed(words: str) -> list[str]:
    return words.split()


_HINDI_TO_99 = _listed(
    "एक दो तीन चार पांच छह सात आठ नौ दस ग्यारह बारह तेरह चौदह पंद्रह सोलह सत्रह अठारह "
    "उन्नीस बीस इक्कीस बाईस तेईस चौबीस पच्चीस छब्बीस सत्ताईस अट्ठाईस उनतीस तीस इकतीस "
    "बत्तीस तैंतीस चौंतीस पैंतीस छत्तीस सैंतीस अड़तीस उनतालीस चालीस इकतालीस बयालीस "
    "तैंतालीस चौवालीस पैंतालीस छियालीस सैंतालीस अड़तालीस उनचास पचास इक्यावन बावन तिरेपन "
    "चौवन पचपन छप्पन सत्तावन अट्ठावन उनसठ साठ इकसठ बासठ तिरेसठ चौंसठ पैंसठ छियासठ सड़सठ "
    "अड़सठ उनहत्तर सत्तर इकहत्तर बहत्तर तिहत्तर चौहत्तर पचहत्तर छिहत्तर सतहत्तर अठहत्तर "
    "उन्यासी अस्सी इक्यासी बयासी तिरासी चौरासी पचासी छियासी सत्तासी अट्ठासी नवासी नब्बे "
    "इक्यानवे बानवे तिरानवे चौरानवे पचानवे छियानवे सत्तानवे अट्ठानवे निन्यानवे"
)
_ENGLISH = _listed(
    "one two three four five six seven eight nine ten eleven twelve thirteen fourteen "
    "fifteen sixteen seventeen eighteen nineteen"
)
_ENGLISH_TENS = _listed("twenty thirty forty fifty sixty seventy eighty ninety")
_OTHER_WAYS = {
    "पाँच": 5, "छः": 6, "छे": 6, "छ": 6, "पन्द्रह": 15, "पंदरह": 15,
    "ek": 1, "do": 2, "teen": 3, "tin": 3, "char": 4, "chaar": 4, "paanch": 5, "panch": 5,
    "chhe": 6, "chhah": 6, "cheh": 6, "saat": 7, "aath": 8, "nau": 9, "das": 10, "gyarah": 11,
    "barah": 12, "baarah": 12, "terah": 13, "chaudah": 14, "pandrah": 15, "solah": 16,
    "satrah": 17, "atharah": 18, "unnis": 19, "bees": 20, "pachis": 25, "pachchees": 25,
    "pachees": 25, "tees": 30, "chalis": 40, "chaalis": 40, "chalees": 40, "pachas": 50,
    "pachaas": 50, "sattar": 70, "pachattar": 75, "assi": 80, "nabbe": 90,
}  # fmt: skip
VALUES: dict[str, Decimal] = {
    **{one_spelling(word): Decimal(n) for n, word in enumerate(_HINDI_TO_99, 1)},
    **{word: Decimal(n) for n, word in enumerate(_ENGLISH, 1)},
    **{word: Decimal(n * 10) for n, word in enumerate(_ENGLISH_TENS, 2)},
    **{one_spelling(word): Decimal(n) for word, n in _OTHER_WAYS.items()},
    **dict.fromkeys(("dedh", "डेढ़"), Decimal("1.5")),
    **dict.fromkeys(("dhai", "dhaai", "ढाई"), Decimal("2.5")),
}
VALUES = {one_spelling(word): value for word, value in VALUES.items()}
_HUNDRED = {"hundred", "sau", "सौ"}
_LARGE = {
    **dict.fromkeys(("thousand", "hazaar", "hazar", "hajar", "हजार", "हज़ार"), 1_000),
    **dict.fromkeys(("lakh", "lakhs", "लाख"), 100_000),
    **dict.fromkeys(("million", "millions"), 1_000_000),
    **dict.fromkeys(("crore", "crores", "करोड़"), 10_000_000),
}
_LARGE = {one_spelling(word): value for word, value in _LARGE.items()}
_HALF_MORE = {one_spelling(word) for word in ("saade", "saadhe", "sadhe", "साढ़े")}

# "Do" is also "please" at the end of a Hindi request ("logo hata do") and an English verb
_TWO = {"do", "दो"}
_ASKS = {one_spelling(word) for word in (
    "hata", "hataa", "kar", "de", "bana", "banaa", "bhej", "likh", "nikal", "nikaal", "rakh",
    "chhod", "chod", "daal", "dal", "badha", "ghata", "laga", "bata", "dila", "mangwa", "rehne",
    "jod", "i", "we", "you", "they", "to", "can", "could", "not", "will", "would",
    "हटा", "कर", "दे", "बना", "भेज", "लिख", "निकाल", "रख", "छोड़", "डाल", "बढ़ा", "घटा", "लगा",
    "बता", "दिला", "मंगवा", "रहने", "जोड़",
)}  # fmt: skip
_NOT_COUNTED = {"you", "we", "i", "they", "not", "na", "please", "ना", "it"}

_HINDI_DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")
_TOKEN = re.compile(rf"\d+(?:,\d+)*(?:\.\d+)?|[^\W\d]{LETTER}*")
_ONLY_SPACE = re.compile(r"[\s-]*")


# Words for numbers that only Hindi and Hinglish use. "Ek" also means "a", and "do" is English
HINDI_WORDS = frozenset(
    word
    for word in (*VALUES, *_HUNDRED, *_LARGE)
    if word not in {*_ENGLISH, *_ENGLISH_TENS, "hundred", "thousand", "lakh", "lakhs"}
    and word not in {one_spelling(each) for each in ("ek", "एक", "do")}
)


# A sentence with one of these says a number that has to be read before it can be checked
SAYS_A_NUMBER = frozenset(
    (*HINDI_WORDS, *_HUNDRED, *_LARGE, *(w for w, value in VALUES.items() if value > 12))
)


def in_digits(text: str, *, leave: frozenset[str] = frozenset()) -> str:
    """The text with every number in digits. Everything else stays, in small letters.
    Words in ``leave`` are not read as numbers."""
    text = one_spelling(text).translate(_HINDI_DIGITS)
    tokens = list(_TOKEN.finditer(text))
    out, end = [], 0
    for start, stop, value in _numbers(text, tokens, leave):
        out += [text[end:start], plain(value)]
        end = stop
    return "".join([*out, text[end:]])


def _numbers(
    text: str, tokens: list[re.Match], leave: frozenset[str]
) -> list[tuple[int, int, Decimal]]:
    """Where a number stands, and how much it is."""
    found: list[tuple[int, int, Decimal]] = []
    run = _Run()
    for at, token in enumerate(tokens):
        word = token.group()
        near = at > 0 and _ONLY_SPACE.fullmatch(text, tokens[at - 1].end(), token.start())
        if not near:
            run.close(found)
        if word in leave:
            run.close(found)
        elif word in _HALF_MORE:
            run.close(found)
            run.begin(token, half=True)
        elif word[0].isdigit():
            run.close(found)
            run.take(token, _literal(word), found, written=True)
        elif word in _HUNDRED:
            run.times(token, 100)
        elif word in _LARGE:
            run.times(token, _LARGE[word])
        elif word in VALUES and not (word in _TWO and _is_no_number(text, tokens, at)):
            run.take(token, VALUES[word], found)
        else:
            run.close(found)
    run.close(found)
    return found


def _literal(number: str) -> Decimal:
    return Decimal(number.replace(",", ""))


def _is_no_number(text: str, tokens: list[re.Match], at: int) -> bool:
    """For "do": nothing is counted after it, or the word before asks for something."""
    before = tokens[at - 1].group() if at else ""
    after = ""
    if at + 1 < len(tokens) and _ONLY_SPACE.fullmatch(
        text, tokens[at].end(), tokens[at + 1].start()
    ):
        after = tokens[at + 1].group()
    return not after or before in _ASKS or after in _NOT_COUNTED


class _Run:
    """Number words that stand next to each other: "do sau pachaas" is 250."""

    def __init__(self) -> None:
        self._clear()

    def _clear(self) -> None:
        self.start = self.stop = 0
        self.total = Decimal(0)
        self.part: Decimal | None = None
        self.more = Decimal(0)
        self.known = self.written = False

    def begin(self, token: re.Match, *, half: bool = False) -> None:
        self.start, self.stop = token.start(), token.end()
        self.more = Decimal("0.5") if half else Decimal(0)

    def take(self, token: re.Match, value: Decimal, found: list, *, written: bool = False) -> None:
        """``written``: in digits. After "100" a "5" is another number."""
        if not self.known and not self.more:
            self.begin(token)
        elif self.part is not None:
            together = not self.written and (
                (self.part >= 100 and self.part % 100 == 0 and value < 100)
                or (20 <= self.part < 100 and self.part % 10 == 0 and value < 10)
            )
            if not together:
                # "two three" are two numbers
                self.close(found)
                self.begin(token)
        self.part = (self.part or 0) + value + self.more
        self.more, self.known, self.stop = Decimal(0), True, token.end()
        self.written = written

    def times(self, token: re.Match, size: int) -> None:
        if not self.known:
            self.begin(token)
        part = (1 if self.part is None else self.part) * size
        if size == 100:
            self.part = part
        else:
            self.total, self.part = self.total + part, None
        self.known, self.written, self.stop = True, False, token.end()

    def close(self, found: list) -> None:
        if self.known:
            found.append((self.start, self.stop, self.total + (self.part or 0)))
        self._clear()
