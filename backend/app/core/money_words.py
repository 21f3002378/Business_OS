"""The words that say which amount of money is meant, in English, Hindi and Hinglish.

For the check of a model's answer: "cash ₹5,000" must not pass when ₹5,000 is what is
owed. A word counts at the start of a word, so "earn" also finds "earned".
"""

from __future__ import annotations


def _said(english: str, hindi: str, hinglish: str) -> tuple[str, ...]:
    return tuple(word for text in (english, hindi, hinglish) for word in text.split("|") if word)


CASH = _said(
    "cash|in hand|bank|balance",
    "कैश|नकद|रोकड़|हाथ में|बैंक|पास में",
    "haath|hath|paas mein|pass mein",
)
HELD = _said(
    "held|advance|paid ahead|in advance",
    "एडवांस|अग्रिम|पहले से|पेशगी",
    "pehle se|pahle se|peshgi",
)
OWED_TO_YOU = _said(
    "owes you|owe you|owed to you|customers owe|clients owe|to collect|unpaid|outstanding|"
    "receivable|yet to come|still to come",
    "बकाया|उधार|लेना|लेने|मिलना|मिलने|आना बाकी",
    "baki|baaki|bakaya|udhaar|udhar|lena|lene|milna|milne|aana",
)
YOU_OWE = _said(
    "you owe|to pay|you have to pay|promised|payable|suppliers",
    "देना|देने|देनदारी|चुकाना|चुकाने|भरना",
    "dena|dene|denadari|chukana|chukane|bharna",
)
FREE = _said(
    "free|can spend|to spend|available|spare",
    "खाली|खर्च कर सकते|खर्च कर सकती|बचा हुआ",
    "khali|kharch kar|free|bacha hua",
)
CAME_IN = _said(
    "came in|come in|income|earn|sales|sold|received|revenue|brought",
    "आया|आए|आई|कमाई|आमदनी|बिक्री|मिला|मिले",
    "aaya|aaye|aayi|aya|kamai|kamaya|aamdani|bikri|mila|mile",
)
WENT_OUT = _said(
    "went out|go out|spent|spend|expense|cost|paid",
    "गया|गए|खर्च|लागत|दिया|दिए|भुगतान",
    "gaya|gaye|kharch|lagat|diya|diye",
)
LEFT_OVER = _said(
    "left|over|profit|remain",
    "बचा|बचे|बची|मुनाफा|फायदा|शेष",
    "bacha|bache|bachi|munafa|fayda|faayda",
)
