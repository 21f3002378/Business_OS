"""Template-defined extra fields, stored in ``attributes`` (decision D20).

A template lists fields per record type, for example a credit limit on contacts. The
list is copied into the company when it is created (``settings["fields"]``), and
services check values against it. A company without the list accepts no extra fields.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import date
from typing import Any

from app.core.errors import ValidationFailedError
from app.models.company import Company

FIELD_TYPES = ("text", "integer", "money", "date", "boolean")
MAX_TEXT = 500


def _text(value: Any) -> str:
    if not isinstance(value, str) or not value.strip() or len(value) > MAX_TEXT:
        raise ValueError(f"must be text of at most {MAX_TEXT} characters")
    return value.strip()


def _integer(value: Any) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError("must be a whole number")
    return value


def _money(value: Any) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValueError("must be an amount in the smallest unit (paise), zero or more")
    return value


def _date(value: Any) -> str:
    if isinstance(value, date):
        return value.isoformat()[:10]
    try:
        return date.fromisoformat(value).isoformat()
    except (TypeError, ValueError) as error:
        raise ValueError("must be a date such as 2026-12-31") from error


def _boolean(value: Any) -> bool:
    if not isinstance(value, bool):
        raise ValueError("must be yes or no")
    return value


_CHECKS: dict[str, Callable[[Any], Any]] = {
    "text": _text,
    "integer": _integer,
    "money": _money,
    "date": _date,
    "boolean": _boolean,
}


def field_definitions(company: Company, record_type: str) -> list[dict[str, Any]]:
    return list((company.settings.get("fields") or {}).get(record_type) or [])


def clean_extra_fields(
    company: Company, record_type: str, values: dict[str, Any] | None
) -> dict[str, Any]:
    """Return ``values`` checked and in storable form; ``None`` means "not filled in"."""
    definitions = {field["key"]: field for field in field_definitions(company, record_type)}
    cleaned: dict[str, Any] = {}
    problems: list[dict[str, str]] = []
    for key, value in (values or {}).items():
        definition = definitions.get(key)
        if definition is None:
            problems.append({"field": key, "message": "This company does not use this field."})
        elif value is not None:
            try:
                cleaned[key] = _CHECKS[definition["type"]](value)
            except ValueError as error:
                problems.append({"field": key, "message": f"{definition['label']} {error}."})
    if problems:
        raise ValidationFailedError(problems[0]["message"], fields=problems)
    return cleaned
