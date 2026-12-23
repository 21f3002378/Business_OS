"""Capability packs. ``load_packs`` is the only place that knows which ones exist."""

from __future__ import annotations


def load_packs() -> None:
    from app.engine.packs import register_pack
    from app.engine.tools.media.prepare import register_media_jobs
    from app.packs.client_work import pack as client_work
    from app.packs.inventory import pack as inventory
    from app.packs.social import pack as social
    from app.packs.video import pack as video

    register_media_jobs()
    register_pack(inventory.PACK)
    register_pack(client_work.PACK)
    register_pack(video.PACK)
    register_pack(social.PACK)
