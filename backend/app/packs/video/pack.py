"""What the video pack adds to the product (the pack contract, app/engine/packs.py)."""

from app.engine.packs import Pack
from app.packs.video import models  # noqa: F401  (the tables join the metadata)
from app.packs.video.brief import brief_facts
from app.packs.video.leading import EDIT_KIND
from app.packs.video.receivers import RECEIVER as DOUBTS_RECEIVER
from app.packs.video.taking import ACCEPTED, main_file_of, on_quote_accepted

KEY = "video"

PACK = Pack(
    key=KEY,
    version=1,
    event_types=("video.doubts_ready", "video.doubts_answered", "video.review_done", ACCEPTED),
    event_handlers={"cw.quote_accepted": on_quote_accepted},
    task_kinds=(EDIT_KIND,),
    subject_makers={"main_file": main_file_of},
    receivers=(DOUBTS_RECEIVER,),
    fact_readers={"video_brief": brief_facts},
)
