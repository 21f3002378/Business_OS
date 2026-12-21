"""What the video pack adds to the product (the pack contract, app/engine/packs.py)."""

from app.engine.packs import Pack
from app.packs.video.brief import brief_facts

KEY = "video"

PACK = Pack(
    key=KEY,
    version=1,
    event_types=("video.doubts_ready", "video.doubts_answered", "video.review_done"),
    fact_readers={"video.brief": brief_facts},
)
