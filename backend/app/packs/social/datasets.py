"""What a question about the numbers may ask of the social pack: the dataset ``social_posts``
(S46-10, D290).

One row a post of the newest read export of each platform: the posts of our plans with the numbers
that matched them, and the other posts of the export. The words of the kinds, of "our posts" and
"other posts" come from ``catalog/social/words.json``. No client, no amount, no link.
"""

from __future__ import annotations

import uuid
from datetime import date

import pandas as pd

from app.core.scope import scoped
from app.engine.tools.analysis.datasets import MOST_ROWS, Dataset
from app.extensions import db
from app.packs.social.exports import SHEET_KEY, newest_exports
from app.packs.social.models import SocialPost
from app.packs.social.platforms import platforms, said, words

PACK = "social"
COLUMNS = (
    "day", "platform", "format", "kind", "from_plan", "post",
    "views", "likes", "comments", "shares", "saves", "watch_hours",
)  # fmt: skip
NUMBERS = ("views", "likes", "comments", "shares", "saves", "watch_hours")


def _in(day: date | None, first: date | None, last: date | None) -> bool:
    if day is None:
        return first is None and last is None
    return (first is None or day >= first) and (last is None or day <= last)


def read_social_posts(company_id: uuid.UUID, first: date | None, last: date | None) -> pd.DataFrame:
    said_words = words()["exports"]
    known = platforms()
    newest = newest_exports(company_id)
    rows: list[dict] = []

    def name(key: str) -> str:
        return known[key].name.en if key in known else key

    def kind_word(kind: str | None) -> str | None:
        return said(said_words["kinds"][kind]) if kind in said_words["kinds"] else None

    for post in db.session.scalars(
        scoped(SocialPost, company_id)
        .where(SocialPost.state == "posted")
        .order_by(SocialPost.day, SocialPost.seq)
    ):
        numbers = dict(post.numbers or {})
        sheet = newest.get(post.platform)
        if sheet is None or numbers.get("sheet_id") != str(sheet.id):
            continue
        day = post.posted_at.date() if post.posted_at else post.day
        if not _in(day, first, last):
            continue
        platform = known.get(post.platform)
        form = next((each for each in platform.formats if each.key == post.format), None)
        kind = "clip" if post.new_clip else str((post.material or {}).get("kind") or "video")
        rows.append(
            {
                "day": day,
                "platform": name(post.platform),
                "format": form.label.en if form else post.format,
                "kind": kind_word(kind),
                "from_plan": said(said_words["from_plan"]),
                "post": f"{name(post.platform)} {day.isoformat()} #{post.seq}",
                **{key: numbers.get(key) for key in NUMBERS},
            }
        )
    for platform_key, sheet in newest.items():
        for each in ((sheet.attributes or {}).get(SHEET_KEY) or {}).get("other") or []:
            day = date.fromisoformat(each["day"]) if each.get("day") else None
            if not _in(day, first, last):
                continue
            numbers = each.get("numbers") or {}
            rows.append(
                {
                    "day": day,
                    "platform": name(platform_key),
                    "format": None,
                    "kind": kind_word(each.get("kind")),
                    "from_plan": said(said_words["other"]),
                    "post": said(said_words["other"]),
                    **{key: numbers.get(key) for key in NUMBERS},
                }
            )
    return pd.DataFrame(rows[: MOST_ROWS + 1], columns=list(COLUMNS))


DATASETS = (Dataset("social_posts", PACK, read_social_posts),)
