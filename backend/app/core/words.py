"""Words of a sentence, in English, Hindi and Hinglish. For checks of what a model read in it.

Python's ``\\w`` does not know the vowel signs of Hindi, so it cuts "मोम" into pieces. Every
check that compares words uses the pattern of this file instead.
"""

from __future__ import annotations

import re
import unicodedata

# Hindi letters, vowel signs and digits, without the full stops । and ॥
_HINDI = "ऀ-ॣ०-९ॱ-ॿ"
LETTER = rf"[\w{_HINDI}]"
WORD = re.compile(rf"{LETTER}+")
_HINDI_WORD = re.compile(rf"[{_HINDI}]+")
_ONLY_LETTERS = re.compile(rf"(?:[^\W\d_]|[{_HINDI}])+")

# With one of these, a sentence also speaks of things it does not name
GROUP_WORDS = {
    "all", "everything", "each", "every", "both", "only", "just", "rest", "other",
    "sab", "sabhi", "saare", "sare", "sirf", "baaki", "baki", "dono",
    "सब", "सभी", "सारे", "सारा", "सिर्फ", "केवल", "बाकी", "बाक़ी", "दोनों",
}  # fmt: skip


def one_spelling(text: str) -> str:
    """Small letters, and the same signs for what looks the same."""
    return unicodedata.normalize("NFC", text).casefold()


def shortened(text: str, longest: int) -> str:
    """The text, cut at a space and not in the middle of a word, with "…" when cut."""
    text = " ".join(text.split())
    if len(text) <= longest:
        return text
    room = max(longest - 1, 1)
    cut = text[:room]
    if text[room] != " " and " " in cut:
        cut = cut[: cut.rindex(" ")]
    return cut.rstrip(" ,.;:-") + "…"


def list_words(text: str) -> list[str]:
    return WORD.findall(one_spelling(text))


def says(words: str, text: str) -> bool:
    """One of the words, separated by "|", stands in the text as a whole word."""
    pattern = rf"(?<!{LETTER})(?:{one_spelling(words)})(?!{LETTER})"
    return re.search(pattern, one_spelling(text)) is not None


def words_of(text: str) -> set[str]:
    found = {word for word in _ONLY_LETTERS.findall(one_spelling(text)) if len(word) > 2}
    # "Boxes" also means "box"
    return (
        found | {w[:-1] for w in found if w[-1] == "s"} | {w[:-2] for w in found if w[-2:] == "es"}
    )


def speaks_of(name: str, text: str) -> bool:
    """Does the text name this, also with an English word in Hindi letters ("वेबसाइट")?"""
    if words_of(name) & words_of(text):
        return True
    heard = {sound_of(word) for word in _HINDI_WORD.findall(one_spelling(text))}
    sounds = {sound_of(word) for word in words_of(name)}
    return bool({sound for sound in sounds if len(sound) > 1} & heard)


# --- How a word sounds --------------------------------------------------------------------

_HINDI_SOUNDS = {
    "क": "k", "ख": "k", "ग": "g", "घ": "g", "ङ": "n", "च": "s", "छ": "s", "ज": "j", "झ": "j",
    "ञ": "n", "ट": "t", "ठ": "t", "ड": "d", "ढ": "d", "ण": "n", "त": "t", "थ": "t", "द": "d",
    "ध": "d", "न": "n", "प": "p", "फ": "f", "ब": "b", "भ": "b", "म": "m", "य": "", "र": "r",
    "ल": "l", "व": "v", "श": "s", "ष": "s", "स": "s", "ह": "h", "ं": "n", "ँ": "n",
}  # fmt: skip
_ENGLISH_SOUNDS = [
    ("tch", "s"), ("ch", "s"), ("sh", "s"), ("ph", "f"), ("ck", "k"), ("qu", "kv"), ("th", "t"),
    ("ce", "se"), ("ci", "si"), ("cy", "sy"), ("ge", "je"), ("x", "ks"), ("w", "v"), ("z", "j"),
    ("q", "k"),
]  # fmt: skip


def sound_of(word: str) -> str:
    """Only the consonants, roughly. Good enough to check a choice, never to make one."""
    if _HINDI_WORD.fullmatch(word):
        sounds = "".join(_HINDI_SOUNDS.get(sign, "") for sign in word)
    else:
        for written, spoken in _ENGLISH_SOUNDS:
            # Small letters are still to be read, capital ones are sounds already.
            # "Brochure" and "brush" sound alike for us, so ch counts as sh
            word = word.replace(written, spoken.upper())
        word = word.replace("c", "k").lower()
        sounds = re.sub(r"[^bcdfghjklmnprstv]", "", word)
    return re.sub(r"(.)\1+", r"\1", sounds)
