"""What the video pack adds to the product (the pack contract, app/engine/packs.py)."""

from app.engine.packs import Pack
from app.packs.client_work.deliveries import register_extra_lines
from app.packs.social.readers import (
    ClipSource,
    register_clip_source,
    register_material_reader,
    register_order_details,
)
from app.packs.video import models  # noqa: F401  (the tables join the metadata)
from app.packs.video.api import bp
from app.packs.video.brief import brief_facts
from app.packs.video.clip_jobs import JOBS as CLIP_JOBS
from app.packs.video.clip_orders import clip_order
from app.packs.video.consent_api import bp as consent_bp
from app.packs.video.cut_api import bp as cut_bp
from app.packs.video.datasets import DATASETS
from app.packs.video.doubting import apply_defaults, on_doubts_ready
from app.packs.video.health import READERS as HEALTH_READERS
from app.packs.video.leading import EDIT_KIND
from app.packs.video.narrated import JOBS as NARRATED_JOBS
from app.packs.video.narrated import SCRIPT_RECEIVER, SHOTS_RECEIVER, reminder_for_quote
from app.packs.video.posts_material import final_clips, finals_for, order_details, order_for_posts
from app.packs.video.receivers import (
    ANSWER_RECEIVER,
    CHAPTERS_RECEIVER,
    CUT_RECEIVER,
    MOMENTS_RECEIVER,
    NOTE_RECEIVER,
    NOTES_RECEIVER,
    PLAN_RECEIVER,
    TITLES_RECEIVER,
)
from app.packs.video.receivers import RECEIVER as DOUBTS_RECEIVER
from app.packs.video.rendering import JOBS as RENDER_JOBS
from app.packs.video.review_api import bp as review_bp
from app.packs.video.reviewing import on_delivery_sent, on_final_ready
from app.packs.video.taking import ACCEPTED, main_file_of, on_quote_accepted
from app.packs.video.talks import JOBS as TALK_JOBS
from app.packs.video.thumbnails import JOBS as THUMB_JOBS
from app.packs.video.thumbnails import PICK_RECEIVER
from app.packs.video.voice_consents import remove_copies

KEY = "video"

PACK = Pack(
    key=KEY,
    version=1,
    blueprints=(bp, cut_bp, review_bp, consent_bp),
    event_types=(
        "video.doubts_ready",
        "video.doubts_message_ready",
        "video.doubts_asked",
        "video.doubts_answer_pasted",
        "video.doubts_answered",
        "video.doubts_defaulted",
        "video.review_done",
        "video.cut_chosen",
        "video.plan_ready",
        "video.plan_approved",
        "video.plan_changed",
        "video.cut_built",
        "video.titles_ready",
        "video.final_pressed",
        "video.final_ready",
        "video.review_answered",
        "video.review_approved",
        "video.round_given",
        "video.comment_pasted",
        "video.consent_recorded",
        "video.consent_valid",
        "video.consent_withdrawn",
        "video.voice_ready",
        "video.shots_picked",
        ACCEPTED,
    ),
    event_handlers={
        "cw.quote_accepted": on_quote_accepted,
        "video.doubts_ready": on_doubts_ready,
        "video.final_ready": on_final_ready,
        "cw.delivery_sent": on_delivery_sent,
    },
    task_kinds=(EDIT_KIND,),
    subject_makers={"main_file": main_file_of, "clip_order": clip_order},
    receivers=(
        DOUBTS_RECEIVER,
        ANSWER_RECEIVER,
        CUT_RECEIVER,
        PLAN_RECEIVER,
        TITLES_RECEIVER,
        SCRIPT_RECEIVER,
        SHOTS_RECEIVER,
        NOTE_RECEIVER,
        MOMENTS_RECEIVER,
        CHAPTERS_RECEIVER,
        NOTES_RECEIVER,
        PICK_RECEIVER,
    ),
    daily=(apply_defaults, remove_copies),
    fact_readers={"video_brief": brief_facts},
    # media.render and media.check, on the media queue (S39-05, S39-06)
    jobs=(*RENDER_JOBS, *CLIP_JOBS, *THUMB_JOBS, *TALK_JOBS, *NARRATED_JOBS),
    datasets=DATASETS,
    health=HEALTH_READERS,
)

# The message that sends a finished video reminds the owner of the AI label of a voice (S43-11)
register_extra_lines(reminder_for_quote)

# What the social media team may post from (S46-04): a finished video's details and short clips
register_order_details(KEY, order_details)
register_material_reader(KEY, final_clips)
# ... and the short clips a plan of posts asks for (S46-07)
register_clip_source(KEY, ClipSource(order=order_for_posts, finals=finals_for))
