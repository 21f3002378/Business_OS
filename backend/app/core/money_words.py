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
    "held|advance|paid ahead|in advance|ahead",
    "एडवांस|अग्रिम|पहले से|पेशगी|के लिए रखा|के लिए रखे|रखा|रखे|रखी",
    "pehle se|pahle se|peshgi|ke liye rakha|ke liye rakhe|rakha|rakhe|rakhi",
)
OWED_TO_YOU = _said(
    "owes you|owe you|owed to you|customers owe|clients owe|to collect|unpaid|outstanding|"
    "receivable|yet to come|still to come",
    # "Customers aapko dene hain" is money for the owner, so who gives is named too
    "बकाया|बाकी|उधार|लेना|लेने|मिलना|मिलने|आना बाकी|ग्राहकों से|ग्राहक आपको|ग्राहकों को आपको",
    "baki|baaki|bakaya|udhaar|udhar|lena|lene|milna|milne|aana|customers se|clients se|"
    "customers aapko|clients aapko|customers aapka|clients aapka|"
    "customers ko aapko|clients ko aapko|grahak aapko|"
    "customers aap ko|clients aap ko|grahak aap ko",
)
YOU_OWE = _said(
    "you owe|to pay|you have to pay|promised|payable|suppliers",
    "देना|देने|देनदारी|चुकाना|चुकाने|भरना",
    "dena|dene|denadari|chukana|chukane|bharna",
)
FREE = _said(
    "free|can spend|to spend|available|spare",
    "खाली|खुला|खुली|खुले|खर्च करने|खर्च के लिए|खर्च कर सकते|खर्च कर सकती|बचा हुआ",
    "khali|khula|khuli|khule|kharch kar|kharch ke liye|free|bacha hua",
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
LOSS = _said(
    "loss|lost|more went out",
    "घाटा|घाटे|नुकसान",
    "ghata|ghaata|ghate|nuksan|nuksaan",
)
# The money the owner puts in is no income, so no word for income stands here
FROM_OWNER = _said(
    "owner|put in|you added|your own money",
    "मालिक|आपने डाल|आपने लगा|अपने पैसे",
    "malik|aapne daal|aapne dala|aapne laga|apne paise",
)
# A request that waits, a rule, and work that is not billed yet have amounts of their own
REQUESTED = _said(
    "request|waiting|waits|wait for|approv|order|buy|purchase|pay",
    "अनुरोध|मंज़ूरी|खरीद|इंतज़ार|ऑर्डर|भुगतान",
    "manzoori|manzuri|kharid|intezaar|intezar|order",
)
LEFT_AFTER = _said(
    "after|left|remain",
    "बाद|बचे|बचेंगे|बचेगा",
    "baad|bache|bachega|bachenge",
)
LIMIT = _said(
    "limit|above|over|more than|rule|ask",
    "सीमा|ऊपर|ज़्यादा|अधिक|नियम",
    "limit|zyada|jyada|upar|seema|niyam",
)
TO_BILL = _said(
    "bill|job|still|open",
    "बिल|काम|बाकी",
    "bill|kaam|baaki|baki",
)
