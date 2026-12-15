"""Checks what a model wrote against what the code calculated (decision D31).

Every number, date, amount of money and name in a sentence must belong to the things the
sentence talks about. Whatever is wrong is said in words the model can act on.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Iterator
from contextlib import suppress
from dataclasses import dataclass, field
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from app.core.spoken_numbers import HINDI_WORDS, in_digits
from app.core.words import LETTER, WORD, one_spelling

NUMBER_WORDS = {
    "two": "2",
    "three": "3",
    "four": "4",
    "five": "5",
    "six": "6",
    "seven": "7",
    "eight": "8",
    "nine": "9",
    "ten": "10",
    "eleven": "11",
    "twelve": "12",
}
MONTHS = [
    "january",
    "february",
    "march",
    "april",
    "may",
    "june",
    "july",
    "august",
    "september",
    "october",
    "november",
    "december",
]
_MONTH = "|".join(f"{month[:3]}(?:{month[3:]})?" if month != "may" else month for month in MONTHS)
_WORD = re.compile(rf"\b({'|'.join(NUMBER_WORDS)})\b", re.IGNORECASE)
_ISO_DATE = re.compile(r"\b(\d{4})-(\d{2})-(\d{2})\b")
_DAY_FIRST = re.compile(
    rf"\b(\d{{1,2}})(?:st|nd|rd|th)?(?: of)? ({_MONTH})\b(?:,? (\d{{4}})\b)?", re.IGNORECASE
)
_MONTH_FIRST = re.compile(
    rf"\b({_MONTH}) (\d{{1,2}})(?:st|nd|rd|th)?\b(?:,? (\d{{4}})\b)?", re.IGNORECASE
)
_MONEY = re.compile(
    r"(?:₹|\bRs\.?|\bINR|\brupees|\brupaye|रुपये|रुपए|रु\.)\s*(?P<before>\d[\d,]*(?:\.\d+)?)"
    r"(?P<scale>\s*(?:lakhs?|crores?|thousand|k|hazaar|hazar|लाख|करोड़|हज़ार|हजार)(?!\w))?"
    r"|(?<![\w.,])(?P<after>\d[\d,]*(?:\.\d+)?)\s*(?:rupees|INR|rupaye|rupay|रुपये|रुपए|रुपया)(?!\w)",
    re.IGNORECASE,
)
_PERCENT = re.compile(
    r"(?<![\w.,])(\d[\d,]*(?:\.\d+)?)\s*(?:%|per ?cent\b|pratishat\b|प्रतिशत)", re.IGNORECASE
)
# The full stop of "Rs. 500" ends no sentence. Hindi ends one with a bar
_SENTENCE_END = re.compile(r"(?<=[.!?;।])(?<![Rr]s\.)(?<!RS\.)\s+|\s*\n+\s*")
# The comma inside 12,345 has no space after it
_CLAUSE_END = re.compile(
    r",\s+|\s+(?:and|but|while|aur|lekin|par|magar|और|लेकिन|मगर)\s+", re.IGNORECASE
)
_HINDI_DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")
_HINDI_MONTHS = {
    "january": "जनवरी",
    "february": "फरवरी|फ़रवरी",
    "march": "मार्च",
    "april": "अप्रैल",
    "may": "मई",
    "june": "जून",
    "july": "जुलाई",
    "august": "अगस्त",
    "september": "सितंबर|सितम्बर",
    "october": "अक्टूबर|अक्तूबर",
    "november": "नवंबर|नवम्बर",
    "december": "दिसंबर|दिसम्बर",
}
# The Hindi word for a unit, and the English one it stands for
_UNIT_WORDS = {
    "din": "days",
    "dino": "days",
    "dinon": "days",
    "दिन": "days",
    "hafte": "weeks",
    "हफ्ते": "weeks",
    "हफ़्ते": "weeks",
    "mahine": "months",
    "महीने": "months",
    "महीना": "months",
    "peace": "pieces",
    "पीस": "pieces",
    "kilo": "kg",
    "किलो": "kg",
}
_TOOL_NAME = re.compile(r"\b[a-z]+_[a-z_]+\b")
# Two capitalised words in a row look like the name of someone or something
_PROPER_NAME = re.compile(r"\b[A-Z][a-z]+(?: [A-Z][a-z]*)+\b")


@dataclass
class Facts:
    """What is true about one thing, for example one material."""

    days: set[Decimal] = field(default_factory=set)
    # (2.5, "kg")
    amounts: set[tuple[Decimal, str]] = field(default_factory=set)
    dates: set[date] = field(default_factory=set)
    money_minor: set[int] = field(default_factory=set)
    percents: set[Decimal] = field(default_factory=set)


@dataclass(frozen=True)
class _Labelled:
    """An amount that belongs to no thing, for example the cash that is left. A sentence
    may only give it with one of the words that say which amount it is."""

    amount_minor: int
    words: tuple[str, ...]


class FactBook:
    """``units`` are those a quantity may have. ``alias`` is the word that stands before the
    letters of made-up names, for example "Supplier" for Supplier A and Supplier B, or
    several such words."""

    def __init__(
        self,
        units: Iterable[str] = (),
        *,
        alias: str | tuple[str, ...] | None = None,
        names_only: bool = False,
    ) -> None:
        self.general = Facts()
        # Numbers without a unit that may stand anywhere, for example how many items are low
        self.counts: set[Decimal] = set()
        self._about: dict[str, Facts] = {}
        self._labelled: list[_Labelled] = []
        self._units = tuple(units)
        words = (alias,) if isinstance(alias, str) else alias or ()
        self._alias = re.compile(rf"\b(?:{'|'.join(words)}) [A-Z]+\b") if words else None
        # Also refuse proper names that are not in the book
        self._names_only = names_only
        units = ("days?", "weeks?", "months?", "hours?", "pieces?", *self._units, *_UNIT_WORDS)
        self._number = re.compile(
            r"(?<![\w.,])(?P<number>\d[\d,]*(?:\.\d+)?)"
            r"(?:[\s-]*(?P<unit>" + "|".join(sorted(units, key=len, reverse=True)) + r")(?!\w))?",
            re.IGNORECASE,
        )

    def about(self, name: str) -> Facts:
        """The facts of one thing, to add to."""
        return self._about.setdefault(name, Facts())

    def label(self, amount_minor: int, *words: str) -> None:
        self._labelled.append(_Labelled(amount_minor, words))

    def learn(self, text: str, *, year: int, money_next_to: tuple[str, ...] = ()) -> None:
        """Take every number of a text that is known to be true, for example a colleague's
        sentence. With ``money_next_to`` its amounts count only beside one of those words."""
        text = _in_english(text)
        for match in _DAY_FIRST.finditer(text):
            with suppress(ValueError):
                found = date(int(match[3] or year), _month_number(match[2]), int(match[1]))
                self.general.dates.add(found)
        for pattern in (_ISO_DATE, _DAY_FIRST, _MONTH_FIRST):
            text = pattern.sub(" ", text)
        for match in _MONEY.finditer(text):
            amount_minor = int(_decimal(match["before"] or match["after"]) * 100)
            if money_next_to:
                self.label(amount_minor, *money_next_to)
            else:
                self.general.money_minor.add(amount_minor)
        text = _MONEY.sub(" ", text)
        self.general.percents |= {_decimal(match[1]) for match in _PERCENT.finditer(text)}
        for match in self._number.finditer(_PERCENT.sub(" ", text)):
            value, unit = _decimal(match["number"]), (match["unit"] or "").lower()
            if unit.startswith("day"):
                self.general.days.add(value)
            elif unit.startswith("piece"):
                self.general.amounts.add((value, "pcs"))
            else:
                self.counts.add(value)

    def check(self, field: str, text: str, *, longest: int, about: str | None = None) -> list[str]:
        """What is wrong with one text. Each sentence answers for the things it names, or
        for those of the sentence before when it names none."""
        problems = []
        text = _in_english(text)
        if len(text) > longest:
            problems.append(f"{field}: it is too long. Use one or two short sentences.")
        if _TOOL_NAME.search(text):
            problems.append(f"{field}: do not mention tools.")
        # Longest first: one name may be the start of another
        names = sorted(self._about, key=len, reverse=True)
        exact = {name.casefold(): name for name in names}
        # "Glass jars" also names the item "Glass jar"
        any_name = re.compile(
            rf"(?<!\w)({'|'.join(map(re.escape, names))})(?:e?s)?(?!\w)" if names else r"(?!)",
            re.IGNORECASE,
        )
        always = [about] if about else []
        known = always
        for sentence in _SENTENCE_END.split(text):
            found = [exact[name.casefold()] for name in any_name.findall(sentence)]
            if found:
                known = [*always, *found]
            # Without the names: "pack of 6" is not a claim
            rest = any_name.sub(" ", sentence)
            problems += [f"{field}: {p}" for p in self._wrong_names(rest)]
            problems += [f"{field}: {p}" for p in self._wrong_numbers(rest, known)]
        return problems

    def _wrong_names(self, sentence: str) -> Iterator[str]:
        if self._alias:
            for name in self._alias.findall(sentence):
                yield f"there is no {name}."
            sentence = self._alias.sub(" ", sentence)
        if self._names_only:
            for pattern in (_DAY_FIRST, _MONTH_FIRST):
                sentence = pattern.sub(" ", sentence)
            for name in _PROPER_NAME.findall(sentence):
                yield f"{name!r} is not a name you were given."

    def _wrong_numbers(self, sentence: str, names: list[str]) -> Iterator[str]:
        of = f"for {' or '.join(dict.fromkeys(names))}" if names else "here"
        facts = [self.general, *(self._about[name] for name in names)]

        if any(one_spelling(word) in HINDI_WORDS for word in WORD.findall(sentence)):
            # "paanch din" says a number too
            sentence = in_digits(sentence, leave=_NOT_A_NUMBER)
        dates = set().union(*(each.dates for each in facts))
        for written, right in _dates(sentence, dates):
            if not right:
                yield f"the date {written} is not right {of}."
        for pattern in (_ISO_DATE, _DAY_FIRST, _MONTH_FIRST):
            sentence = pattern.sub(" ", sentence)

        money = set().union(*(each.money_minor for each in facts))
        for clause in _CLAUSE_END.split(sentence):
            for match in _MONEY.finditer(clause):
                allowed = money | self._labelled_in(clause, sentence)
                value = match["before"] or match["after"]
                if match["scale"] or not _is_amount(value, allowed):
                    yield f"the amount {match[0].strip()!r} is not right {of}."
                    if not match["scale"] and (meant := self._meant_by(value)):
                        yield (
                            f"{match[0].strip()!r} is the amount for {meant!r}. Say it in a "
                            "sentence of its own, with words that mean that."
                        )
        sentence = _MONEY.sub(" ", sentence)

        percents = set().union(*(each.percents for each in facts))
        for match in _PERCENT.finditer(sentence):
            if _decimal(match[1]) not in percents:
                yield f"the number {match[0].strip()!r} is not right {of}."
        sentence = _PERCENT.sub(" ", sentence)

        sentence = _WORD.sub(lambda word: NUMBER_WORDS[word[0].lower()], sentence)
        days = set().union(*(each.days for each in facts))
        amounts = set().union(*(each.amounts for each in facts))
        for match in self._number.finditer(sentence):
            value = _decimal(match["number"])
            unit = (match["unit"] or "").lower()
            unit = _UNIT_WORDS.get(unit, unit)
            if unit.startswith("day"):
                right = value in days
            elif unit.startswith("piece"):
                right = (value, "pcs") in amounts
            elif unit in self._units:
                right = (value, unit) in amounts
            elif unit:
                right = False
            else:
                right = value in self.counts | days | {amount for amount, _ in amounts}
            if not right:
                yield f"the number {match[0].strip()!r} is not right {of}."

    def _meant_by(self, value: str) -> str | None:
        """What an amount that stands beside the wrong words belongs to."""
        return next(
            (each.words[0] for each in self._labelled if _is_amount(value, {each.amount_minor})),
            None,
        )

    def _labelled_in(self, clause: str, sentence: str) -> set[int]:
        """The amounts whose words are next to the number, or else anywhere in the sentence."""
        for text in (clause.casefold(), sentence.casefold()):
            found = {
                each.amount_minor
                for each in self._labelled
                if any(re.search(rf"\b{re.escape(word)}", text) for word in each.words)
            }
            if found:
                return found
        return set()


def _in_english(text: str) -> str:
    """Digits and the names of months as the rest of the check reads them."""
    text = text.translate(_HINDI_DIGITS)
    for month, hindi in _HINDI_MONTHS.items():
        text = re.sub(rf"(?<!{LETTER})(?:{hindi})(?!{LETTER})", month, text)
    return text


_NOT_A_NUMBER = frozenset(one_spelling(word) for word in ("ek", "एक", "one"))


def proper_names(text: str) -> list[str]:
    """What looks like the name of someone or something, without the months of dates."""
    for pattern in (_DAY_FIRST, _MONTH_FIRST):
        text = pattern.sub(" ", text)
    return _PROPER_NAME.findall(text)


def spoken_date(day: date) -> str:
    """ "20 December": how a date is given to a model and how the owner reads it."""
    return f"{day.day} {MONTHS[day.month - 1].capitalize()}"


def _decimal(text: str) -> Decimal:
    return Decimal(text.replace(",", ""))


def _is_amount(text: str, allowed: set[int]) -> bool:
    """Exact, or rounded to whole rupees."""
    value = _decimal(text)
    if value != value.to_integral_value():
        return value * 100 in allowed
    return any(
        value == (Decimal(minor) / 100).quantize(Decimal(1), rounding=ROUND_HALF_UP)
        for minor in allowed
    )


def _dates(sentence: str, known: set[date]) -> Iterator[tuple[str, bool]]:
    """Every date in a sentence, and whether it is one of the known ones."""

    def fits(day: str, month: int, year: str | None) -> bool:
        return any(
            (each.day, each.month) == (int(day), month) and year in (None, str(each.year))
            for each in known
        )

    for match in _ISO_DATE.finditer(sentence):
        yield match[0], fits(match[3], int(match[2]), match[1])
    for match in _DAY_FIRST.finditer(sentence):
        yield match[0], fits(match[1], _month_number(match[2]), match[3])
    for match in _MONTH_FIRST.finditer(_DAY_FIRST.sub(" ", sentence)):
        yield match[0], fits(match[2], _month_number(match[1]), match[3])


def _month_number(name: str) -> int:
    return next(number for number, month in enumerate(MONTHS, 1) if month.startswith(name.lower()))
