"""What the social media team may post from: the readers that other packs register (S46-04).

The social pack knows no trade and no other pack's tables. The client work pack registers a reader
of finished work, the video pack the details of a finished video and its short clips, the
inventory pack the products with photos. Each gives :class:`Material` in plain values: a title, a
kind (``video``, ``clip`` or ``photo``), a shape, seconds, a file or a link. A reader never gives a
client's name, a contact or an amount of money (D68, D288).

This module imports nothing heavy, so any pack may import it (the way
``client_work.deliveries.register_extra_lines`` is used).
"""

from __future__ import annotations

import uuid
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from datetime import date
from typing import Any

# The order's own switch "May be posted" (S46-04): {"value", "by", "on"} in its attributes
MAY_POST = "may_post"
# "About this product" (S46-04): a short line in the item's attributes
ABOUT = "social_about"
# The owner type of a product photo in the media store
ITEM = "item"


@dataclass
class Material:
    """One thing that may be posted, as code sees it. ``key`` is ``<type>:<id>``."""

    type: str  # "order", "clip" or "item"
    id: str
    kind: str  # "video", "clip" or "photo"
    title: str
    shape: str | None = None
    seconds: float | None = None
    finished_on: date | None = None
    file_ids: list[str] = field(default_factory=list)
    link: str | None = None
    can_give_clips: bool = False
    # For a clip: its hook; for a product: its "about" line
    about: str = ""
    # Pieces sold in the last days (products only)
    sold: int | None = None
    # Finished work of a client (its switch is off until the owner allows it) or our own
    client_work: bool = False
    may_post: bool = True
    # The order a clip was cut from, for the page
    from_id: str | None = None
    # What kind of work it is, in the pack's own words, when there is no title
    label: str = ""

    @property
    def key(self) -> str:
        return f"{self.type}:{self.id}"

    def source(self) -> dict[str, Any]:
        return {
            "type": self.type,
            "id": self.id,
            "file_ids": list(self.file_ids),
            "link": self.link,
        }


def shape_of(width: Any, height: Any) -> str | None:
    """The nearest shape a platform knows, from a picture's size."""
    try:
        ratio = float(width) / float(height)
    except (TypeError, ValueError, ZeroDivisionError):
        return None
    if ratio >= 1.2:
        return "16:9"
    if ratio >= 0.9:
        return "1:1"
    if ratio >= 0.72:
        return "4:5"
    return "9:16"


def shape_of_probe(probe: Mapping[str, Any] | None) -> str | None:
    for stream in (probe or {}).get("streams") or []:
        if stream.get("codec_type") == "video" and stream.get("width"):
            return shape_of(stream.get("width"), stream.get("height"))
    return None


@dataclass(frozen=True)
class ClipSource:
    """Short clips that another team makes for a plan of posts (S46-07). The social pack does
    not know which team or which tables: the pack that cuts clips registers this."""

    # order(company_id, *, talk_id, asked_by, count, settings, platforms) -> {"enquiry_id": ...}:
    # one internal order of ``count`` clips from the talk, made once for each ``asked_by``
    order: Callable[..., dict[str, str]]
    # finals(company_id, asked_by) -> [{"file_id", "title", "hook", "seconds"}] in their order;
    # [] while none is final. Titles and hooks never name a client
    finals: Callable[[uuid.UUID, uuid.UUID], list[dict[str, Any]]]


# reader(company_id, today, days) -> materials; ``days``: {"finished": 180, "sold": 30}
MaterialReader = Callable[[uuid.UUID, date, Mapping[str, int]], list[Material]]
# details(company_id, enquiry_id) -> {"kind", "title", "shape", "seconds", "file_ids",
# "can_give_clips", "skip"} or None (the pack knows nothing of this order)
OrderDetails = Callable[[uuid.UUID, uuid.UUID], dict[str, Any] | None]
# price(company_id, item_id) -> the product's price as the owner reads it ("₹1,200"), or None
PriceReader = Callable[[uuid.UUID, uuid.UUID], str | None]
_readers: list[tuple[str, MaterialReader]] = []
_details: list[tuple[str, OrderDetails]] = []
_clip_sources: list[tuple[str, ClipSource]] = []
_prices: list[tuple[str, PriceReader]] = []


def register_material_reader(pack: str, reader: MaterialReader) -> None:
    """A pack's reader runs only for a company that uses the pack."""
    if (pack, reader) not in _readers:
        _readers.append((pack, reader))


def register_order_details(pack: str, details: OrderDetails) -> None:
    if (pack, details) not in _details:
        _details.append((pack, details))


def readers(packs: set[str]) -> list[MaterialReader]:
    return [reader for pack, reader in _readers if pack in packs]


def details_of(company_id: uuid.UUID, enquiry_id: uuid.UUID, packs: set[str]) -> dict[str, Any]:
    """What the packs the company uses know of a finished order, merged."""
    found: dict[str, Any] = {}
    for pack, details in _details:
        if pack in packs:
            found |= details(company_id, enquiry_id) or {}
    return found


def register_clip_source(pack: str, source: ClipSource) -> None:
    if (pack, source) not in _clip_sources:
        _clip_sources.append((pack, source))


def clip_source(packs: set[str]) -> ClipSource | None:
    """Who makes short clips for this company, if a pack it uses can."""
    return next((source for pack, source in _clip_sources if pack in packs), None)


def register_price_reader(pack: str, reader: PriceReader) -> None:
    if (pack, reader) not in _prices:
        _prices.append((pack, reader))


def price_of(company_id: uuid.UUID, item_id: uuid.UUID, packs: set[str]) -> str | None:
    """The price of a product, only for a post whose owner ticked "Show the price" (S46-08)."""
    for pack, reader in _prices:
        if pack in packs and (found := reader(company_id, item_id)):
            return found
    return None
