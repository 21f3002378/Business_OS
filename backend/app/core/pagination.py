"""Cursor pagination for lists (design-v3 section 9).

A cursor holds the sort values of the last row on a page. The next page starts right
after them, so rows added meanwhile never shift or repeat a page.
"""

from __future__ import annotations

import base64
import json
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime
from typing import Any

from pydantic_core import to_jsonable_python
from sqlalchemy import Select, tuple_

from app.core.errors import ValidationFailedError
from app.extensions import db

DEFAULT_LIMIT = 50
MAX_LIMIT = 200

_PARSERS: dict[type, Callable[[Any], Any]] = {
    str: str,
    int: int,
    date: date.fromisoformat,
    datetime: datetime.fromisoformat,
    uuid.UUID: uuid.UUID,
}


@dataclass(frozen=True)
class Page:
    items: list[Any]
    next_cursor: str | None


def _encode(values: list[Any]) -> str:
    raw = json.dumps(to_jsonable_python(values)).encode()
    return base64.urlsafe_b64encode(raw).decode()


def _decode(cursor: str, columns: list[Any]) -> list[Any]:
    try:
        values = json.loads(base64.urlsafe_b64decode(cursor.encode()))
        if not isinstance(values, list) or len(values) != len(columns):
            raise ValueError("wrong number of values")
        return [
            _PARSERS[column.type.python_type](value)
            for column, value in zip(columns, values, strict=True)
        ]
    except (ValueError, TypeError, KeyError) as error:
        raise ValidationFailedError(
            "This page link is no longer valid. Start again from the first page.",
            code="bad_cursor",
        ) from error


def paginate(
    query: Select,
    columns: list[Any],
    *,
    cursor: str | None = None,
    limit: int | None = None,
    newest_first: bool = False,
) -> Page:
    """Run ``query`` one page at a time. ``columns`` must end with a unique one."""
    limit = min(max(limit or DEFAULT_LIMIT, 1), MAX_LIMIT)
    if cursor:
        position = tuple_(*_decode(cursor, columns), types=[column.type for column in columns])
        here = tuple_(*columns)
        query = query.where(here < position if newest_first else here > position)
    order = [column.desc() if newest_first else column.asc() for column in columns]
    rows = list(db.session.scalars(query.order_by(*order).limit(limit + 1)).all())
    page = rows[:limit]
    more = len(rows) > limit
    last = [getattr(page[-1], column.key) for column in columns] if more else None
    return Page(items=page, next_cursor=_encode(last) if last else None)
