"""Capability packs. ``load_packs`` is the only place that knows which ones exist."""

from __future__ import annotations


def load_packs() -> None:
    from app.core.packs import register_pack
    from app.packs.inventory import pack as inventory

    register_pack(inventory.PACK)
