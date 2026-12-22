"""Who takes an accepted order instead of a person (S38-08).

By default an accepted order goes to the studio lead, who writes the brief and plans the steps for
a person who edits. Another pack may say "a workflow takes this order": it registers a function
here. Then the studio lead leaves the order alone. The pack that takes it starts its own run."""

from __future__ import annotations

import uuid
from collections.abc import Callable

_takers: list[Callable[[uuid.UUID, uuid.UUID], bool]] = []


def register_taker(taker: Callable[[uuid.UUID, uuid.UUID], bool]) -> None:
    if taker not in _takers:
        _takers.append(taker)


def taken_by_a_workflow(company_id: uuid.UUID, enquiry_id: uuid.UUID) -> bool:
    return any(each(company_id, enquiry_id) for each in _takers)
