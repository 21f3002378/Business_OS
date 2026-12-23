"""What the social pack adds to the product (the pack contract, app/engine/packs.py).

The Marketing department brings it (D283): the month's plan (S46-06), the clip order of a plan
(S46-07), Nikhil's texts (S46-08), the week's pack (S46-09) and the exports (S46-10)."""

from app.core.jobs import BACKGROUND
from app.engine.packs import Pack
from app.engine.tools.jobs import Job
from app.packs.social import (
    exports,
    models,  # noqa: F401  (the tables join the metadata)
    platforms,
)
from app.packs.social.api import bp
from app.packs.social.clips import ATTACH_JOB, CLIP_READY, CLIPS_ATTACHED, MAKER, attach_clips
from app.packs.social.clips import clip_order as social_clip_order
from app.packs.social.datasets import DATASETS
from app.packs.social.health import READERS as HEALTH_READERS
from app.packs.social.leading import LEAD_KIND
from app.packs.social.material import ABOUT_SET, MATERIAL_JOB, MAY_POST_SET, material_job
from app.packs.social.plans import ACCEPTED, PROPOSED
from app.packs.social.plans import RECEIVER as PLAN_RECEIVER
from app.packs.social.settings import SAVED
from app.packs.social.texts import READY
from app.packs.social.texts import RECEIVER as TEXTS_RECEIVER
from app.packs.social.week import POST_DUE, POSTED, PRICE_SET, SKIPPED, WEEK_JOB, week_job

KEY = "social"

# A broken file of catalog/social stops the app at start
platforms.check_all()
exports.exports_file()
exports.worked_file()

PACK = Pack(
    key=KEY,
    version=1,
    blueprints=(bp,),
    event_types=(
        SAVED,
        MAY_POST_SET,
        ABOUT_SET,
        PROPOSED,
        ACCEPTED,
        POST_DUE,
        CLIPS_ATTACHED,
        CLIP_READY,
        READY,
        POSTED,
        SKIPPED,
        PRICE_SET,
        exports.SAVED,
        exports.READ,
        exports.WORKED,
    ),
    task_kinds=(LEAD_KIND,),
    receivers=(PLAN_RECEIVER, TEXTS_RECEIVER),
    jobs=(
        Job(MATERIAL_JOB, BACKGROUND, material_job),
        Job(ATTACH_JOB, BACKGROUND, attach_clips),
        Job(WEEK_JOB, BACKGROUND, week_job),
        Job(exports.READ_JOB, BACKGROUND, exports.read_export),
        Job(exports.WORKED_JOB, BACKGROUND, exports.what_worked),
    ),
    subject_makers={MAKER: social_clip_order},
    datasets=DATASETS,
    health=HEALTH_READERS,
)
