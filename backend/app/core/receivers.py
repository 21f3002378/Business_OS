"""Where the result of an ability goes (S30-08, D174).

An ability does not know the records of a pack. A *receiver* does, and a pack registers one for
each kind of record: ``gather`` collects what the ability reads, ``keep`` stores what it found
(in one transaction with its audit row and event, as every company write) and may stop with
``AskOwner``. This file knows no pack.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from app.core.task_kinds import TaskContext


@dataclass(frozen=True)
class Receiver:
    key: str
    # What the ability reads: {"texts": [...], ...}
    gather: Callable[[TaskContext, Any], dict[str, Any]]
    # What is shown on the task card besides the result
    keep: Callable[[TaskContext, Any, dict[str, Any]], dict[str, Any]]


_receivers: dict[str, Receiver] = {}


def register_receivers(*receivers: Receiver) -> None:
    for receiver in receivers:
        _receivers[receiver.key] = receiver


def get_receiver(key: str) -> Receiver | None:
    return _receivers.get(key)
