"""Money as text, for notes, reports and the command line."""

from __future__ import annotations

SYMBOLS = {"INR": "₹"}


def format_money(amount_minor: int, currency: str, *, ascii_only: bool = False) -> str:
    """123456789 paise as "₹12,34,567.89". Whole amounts drop the decimals."""
    sign = "-" if amount_minor < 0 else ""
    whole, part = divmod(abs(amount_minor), 100)
    digits = _group_indian(str(whole)) if currency == "INR" else f"{whole:,}"
    decimals = f".{part:02d}" if part else ""
    symbol = None if ascii_only else SYMBOLS.get(currency)
    return f"{sign}{symbol or f'{currency} '}{digits}{decimals}"


def _group_indian(digits: str) -> str:
    """Thousands first, then groups of two: 12,34,567."""
    head, tail = digits[:-3], digits[-3:]
    groups = []
    while head:
        groups.insert(0, head[-2:])
        head = head[:-2]
    return ",".join([*groups, tail])
