"""What the social pack adds to the product (the pack contract, app/engine/packs.py).

The Marketing department brings it (D283). The texts of each post (S46-08), the clip order
(S46-07), the week's pack (S46-09) and the exports (S46-10) add their parts here."""

from app.core.jobs import BACKGROUND
from app.engine.packs import Pack
from app.engine.tools.jobs import Job
from app.packs.social import (
    models,  # noqa: F401  (the tables join the metadata)
    platforms,
)
from app.packs.social.api import bp
from app.packs.social.leading import LEAD_KIND
from app.packs.social.material import ABOUT_SET, MATERIAL_JOB, MAY_POST_SET, material_job
from app.packs.social.plans import ACCEPTED, PROPOSED
from app.packs.social.plans import RECEIVER as PLAN_RECEIVER
from app.packs.social.settings import SAVED

KEY = "social"
# The events of the next parts: a post of the coming week needs its texts (S46-09), and more
POST_DUE = "social.post_due"

# A broken file of catalog/social stops the app at start
platforms.check_all()

PACK = Pack(
    key=KEY,
    version=1,
    blueprints=(bp,),
    event_types=(SAVED, MAY_POST_SET, ABOUT_SET, PROPOSED, ACCEPTED, POST_DUE),
    task_kinds=(LEAD_KIND,),
    receivers=(PLAN_RECEIVER,),
    jobs=(Job(MATERIAL_JOB, BACKGROUND, material_job),),
)
