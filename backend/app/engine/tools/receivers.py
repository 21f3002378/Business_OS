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
    # What the ability reads: {"texts": [...], ...}. None: there is nothing new to read
    gather: Callable[[TaskContext, Any], dict[str, Any] | None]
    # What is shown on the task card besides the result
    keep: Callable[[TaskContext, Any, dict[str, Any]], dict[str, Any]]
    # The work could not be done and the owner has to look (the reason, in words): the record
    # says so too, so that nobody waits for a reading that will not come
    stopped: Callable[[TaskContext, Any, str], None] | None = None


_receivers: dict[str, Receiver] = {}


def register_receivers(*receivers: Receiver) -> None:
    for receiver in receivers:
        _receivers[receiver.key] = receiver


def get_receiver(key: str) -> Receiver | None:
    return _receivers.get(key)
