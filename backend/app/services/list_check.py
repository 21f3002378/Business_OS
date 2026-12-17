"""The check of a proposed list (sprint 27): closed lists of choices, enforced by code.

A proposal comes from a model, so nothing in it is trusted: only the known keys are read, and
whatever does not fit is dropped or refused with a sentence the owner can read.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from functools import cache
from pathlib import Path
from typing import Any

KINDS = (
    "text",
    "long_text",
    "number",
    "money",
    "date",
    "yes_no",
    "choice",
    "phone",
    "link_contact",
    "link_member",
)
MOST_FIELDS = 20
MOST_OPTIONS = 12
LONGEST_LABEL = 40
LONGEST_NAME = 80
LONGEST_PURPOSE = 200
DAYS_BEFORE = (0, 1, 2, 3, 7, 14)

_NEVER = Path(__file__).resolve().parents[2] / "talk_data" / "never_fields.json"


@dataclass(frozen=True)
class Checked:
    # None when the proposal is refused
    definition: dict[str, Any] | None
    refusals: tuple[str, ...]


@cache
def _never() -> tuple[re.Pattern[str], ...]:
    words = json.loads(_NEVER.read_text(encoding="utf-8"))["words"]
    return tuple(re.compile(rf"(?<![a-z]){re.escape(word)}(?![a-z])") for word in words)


# A postal PIN code is no secret: it must not be taken for a PIN
_POSTAL = re.compile(r"(?<![a-z])pin ?codes?(?![a-z])")
SECRET_REFUSAL = (
    "This list cannot be made. Card numbers, CVV codes, passwords, PINs, OTPs, bank account "
    "numbers and Aadhaar numbers are never kept in BusinessOS. Ask again without them."
)


def is_secret(words: str) -> bool:
    plain = " ".join(re.sub(r"[_\-./]", " ", words.casefold()).split())
    plain = _POSTAL.sub(" ", plain)
    return any(each.search(plain) for each in _never())


def _words(value: Any) -> str:
    return " ".join(value.split()) if isinstance(value, str) else ""


def check(proposal: Any, posts: set[str]) -> Checked:
    """``posts`` are the keys of the posts of this company: only they can see or change."""
    if not isinstance(proposal, dict):
        return Checked(None, ("The proposal could not be read.",))
    refusals: list[str] = []
    name = _words(proposal.get("name"))
    if not name or len(name) > LONGEST_NAME:
        refusals.append(f"The list needs a name of at most {LONGEST_NAME} letters.")
    elif is_secret(name):
        refusals.append(f"“{name}” is not kept here: passwords and card numbers never are.")
    raw = proposal.get("fields") if isinstance(proposal.get("fields"), list) else []
    fields: list[dict[str, Any]] = []
    for each in raw:
        if not isinstance(each, dict) or each.get("kind") not in KINDS:
            continue
        label = _words(each.get("label"))
        if not label or len(label) > LONGEST_LABEL:
            continue
        options = each.get("options") if isinstance(each.get("options"), list) else []
        options = list(dict.fromkeys(_words(one)[:LONGEST_LABEL] for one in options if _words(one)))
        if is_secret(label) or any(is_secret(one) for one in options):
            refusals.append(
                f"“{label}” is refused: passwords, PINs, OTPs, card numbers and Aadhaar numbers "
                "are never kept in a list."
            )
            continue
        if any(label.casefold() == kept["label"].casefold() for kept in fields):
            continue
        field: dict[str, Any] = {"label": label, "kind": each["kind"]}
        if each["kind"] == "choice":
            if len(options) < 2:
                field["kind"] = "text"
            else:
                field["options"] = options[:MOST_OPTIONS]
        fields.append(field)
    if not fields and not refusals:
        refusals.append("The list needs at least one field.")
    if len(fields) > MOST_FIELDS:
        refusals.append(f"A list has at most {MOST_FIELDS} fields. Ask for a smaller one.")
    if refusals:
        return Checked(None, tuple(refusals))

    def find(label: Any) -> dict[str, Any] | None:
        wanted = _words(label).casefold()
        return next((f for f in fields if f["label"].casefold() == wanted), None)

    title = find(proposal.get("title_field")) or fields[0]
    reminder = None
    asked = proposal.get("reminder")
    if isinstance(asked, dict):
        of = find(asked.get("field"))
        days = asked.get("days_before")
        if of and of["kind"] == "date" and type(days) is int and days in DAYS_BEFORE:
            reminder = {"field": of["label"], "days_before": days}

    def keys(value: Any) -> list[str]:
        found = value if isinstance(value, list) else []
        return [
            key for key in dict.fromkeys(k for k in found if isinstance(k, str)) if key in posts
        ]

    change = keys(proposal.get("change"))
    see = list(dict.fromkeys([*keys(proposal.get("see")), *change]))
    return Checked(
        {
            "name": name,
            "purpose": _words(proposal.get("purpose"))[:LONGEST_PURPOSE],
            "fields": fields,
            "title_field": title["label"],
            "reminder": reminder,
            "see": see,
            "change": change,
        },
        (),
    )
