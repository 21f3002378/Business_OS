"""The states of a post move forward only (S46-03, D285). One table says every allowed step.

A proposed post is ticked (``planned``, or ``waiting_for_clip`` when its short clip is still to be
made) or not (``skipped``) by the owner's **Use this plan**. Its texts make it ``written``, and
``ready`` once its file or link is there; the owner's **I posted it** makes it ``posted``. A newer
plan of the same month makes the posts not yet posted ``outdated``. Nothing goes back.
"""

from __future__ import annotations

from app.core.errors import AppError
from app.packs.social.models import SocialPost

STEPS: dict[str, tuple[str, ...]] = {
    "proposed": ("planned", "waiting_for_clip", "skipped", "outdated"),
    "waiting_for_clip": ("planned", "skipped", "outdated"),
    "planned": ("written", "ready", "skipped", "outdated"),
    "written": ("ready", "posted", "skipped", "outdated"),
    "ready": ("posted", "skipped", "outdated"),
    "skipped": (),
    "posted": (),
    "outdated": (),
}
# A post in one of these may still change; the others are over
OPEN = ("proposed", "waiting_for_clip", "planned", "written", "ready")


class StateError(AppError):
    def __init__(self, before: str, after: str) -> None:
        super().__init__(
            f"A post that is {before.replace('_', ' ')} cannot become {after.replace('_', ' ')}.",
            code="post_state",
            status=409,
        )


def may_move(before: str, after: str) -> bool:
    return after in STEPS.get(before, ())


def move(post: SocialPost, to: str) -> SocialPost:
    """One step forward; the same state again changes nothing."""
    if post.state == to:
        return post
    if not may_move(post.state, to):
        raise StateError(post.state, to)
    post.state = to
    return post
