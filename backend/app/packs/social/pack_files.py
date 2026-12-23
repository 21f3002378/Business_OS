"""The week's pack (S46-09, D289): each post of the week with its file or the link of work delivered
outside the app, its texts by label, and **Download all** as one zip.

All of it is code. File names in the zip are code's (``2027-01-12_instagram_1.mp4``), never a
client's name, and the texts file says the day, the platform, each label and text and the link of
work outside the app. Nothing is sent anywhere: the owner downloads and posts (D103).
"""

from __future__ import annotations

import tempfile
import uuid
import zipfile
from datetime import date, timedelta
from typing import IO, Any

from app.core.errors import AppError
from app.core.scope import scoped
from app.engine.tools.media import store
from app.extensions import db
from app.models.media import MediaFile
from app.packs.social.clips import NOTE
from app.packs.social.models import SocialPost
from app.packs.social.plans import ordered_texts, post_out
from app.packs.social.platforms import plan_rules, platforms, said, word
from app.packs.social.week import DAYS, earlier_not_posted, writing_asked

MEGABYTE = 1024 * 1024


def file_ids_of(post: SocialPost) -> list[uuid.UUID]:
    """The post's own file: its new clip, else the material's files."""
    if post.clip_file_id is not None:
        return [post.clip_file_id]
    if post.new_clip:
        return []
    found = []
    for each in ((post.material or {}).get("source") or {}).get("file_ids") or []:
        try:
            found.append(uuid.UUID(str(each)))
        except ValueError:
            continue
    return found


def _files(company_id: uuid.UUID, ids: list[uuid.UUID]) -> dict[uuid.UUID, MediaFile]:
    if not ids:
        return {}
    return {
        row.id: row
        for row in db.session.scalars(
            scoped(MediaFile, company_id).where(MediaFile.id.in_(ids), MediaFile.state == "ready")
        )
    }


def _link_of(post: SocialPost) -> str | None:
    link = ((post.material or {}).get("source") or {}).get("link")
    return str(link) if link and not file_ids_of(post) else None


def post_in_pack(post: SocialPost, files: dict[uuid.UUID, MediaFile], language: str) -> dict:
    out = post_out(post, language)
    shown = [files[each] for each in file_ids_of(post) if each in files]
    out["files"] = [
        {
            "id": str(each.id),
            "kind": each.kind,
            "size": int(each.size or 0),
            "content_url": (f"/api/v1/companies/{post.company_id}/media/files/{each.id}/content"),
        }
        for each in shown
    ]
    out["link"] = _link_of(post)
    out["writing"] = writing_asked(post)
    out["note"] = (post.attributes or {}).get(NOTE)
    if post.state == "waiting_for_clip" and not out["note"]:
        out["note"] = word("clips.late", language)
    return out


def _of_week(company_id: uuid.UUID, monday: date) -> list[SocialPost]:
    from app.packs.social.week import _week_posts

    return _week_posts(company_id, monday, monday + timedelta(days=DAYS - 1))


def week_of(company_id: uuid.UUID, monday: date, language: str = "en") -> dict[str, Any]:
    """**This week**: the posts of the week in day order, and the earlier ones not marked."""
    rows = _of_week(company_id, monday)
    earlier = earlier_not_posted(company_id, monday)
    files = _files(company_id, [each for row in [*rows, *earlier] for each in file_ids_of(row)])
    size = sum(
        int(files[each].size or 0) for row in rows for each in file_ids_of(row) if each in files
    )
    most = plan_rules().most_pack_mb
    return {
        "monday": monday.isoformat(),
        "sunday": (monday + timedelta(days=DAYS - 1)).isoformat(),
        "posts": [post_in_pack(each, files, language) for each in rows],
        "earlier": [post_in_pack(each, files, language) for each in earlier],
        "size_bytes": size,
        "too_big": size > most * MEGABYTE,
        "most_mb": most,
    }


def zip_name(post: SocialPost, number: int, media: MediaFile) -> str:
    return f"{post.day.isoformat()}_{post.platform}_{number}.{store.extension_of(media.name)}"


def texts_file(rows: list[SocialPost], monday: date, language: str = "en") -> str:
    """The texts of the week, one block a post, as plain text."""
    names = {key: doc.name.model_dump() for key, doc in platforms().items()}
    last = monday + timedelta(days=DAYS - 1)
    lines = [word("week.file", language, first=monday.isoformat(), last=last.isoformat()), ""]
    for row in rows:
        name = said(names[row.platform], language) if row.platform in names else row.platform
        lines.append(f"{row.day.isoformat()} {row.at} {name}".strip())
        for label, text in ordered_texts(row).items():
            lines.append(f"{label}: {text}")
        if link := _link_of(row):
            lines.append(word("week.outside", language, link=link))
        elif not file_ids_of(row):
            lines.append(word("week.no_file", language))
        lines.append("")
    return "\n".join(lines)


def pack_zip(company_id: uuid.UUID, monday: date, language: str = "en") -> tuple[str, IO[bytes]]:
    """**Download all**: the files of the week that are in the app and ``texts.txt``, as one zip
    in a temporary file (stdlib only), read from its start. Above the limit of the data
    (``most_pack_mb``): 409 "Download the files one by one." """
    rows = _of_week(company_id, monday)
    if not rows:
        raise AppError(word("errors.no_week_files", language), code="no_posts", status=404)
    files = _files(company_id, [each for row in rows for each in file_ids_of(row)])
    most = plan_rules().most_pack_mb
    if sum(int(each.size or 0) for each in files.values()) > most * MEGABYTE:
        raise AppError(
            word("errors.pack_too_big", language, most=most), code="pack_too_big", status=409
        )
    buffer = tempfile.SpooledTemporaryFile(max_size=32 * MEGABYTE)  # noqa: SIM115 (sent, then closed)
    counts: dict[tuple[date, str], int] = {}
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_STORED) as made:
        made.writestr("texts.txt", texts_file(rows, monday, language))
        for row in rows:
            for file_id in file_ids_of(row):
                media = files.get(file_id)
                if media is None:
                    continue
                path = store.path_of(media)
                if not path.exists():
                    continue
                counts[(row.day, row.platform)] = counts.get((row.day, row.platform), 0) + 1
                made.write(path, zip_name(row, counts[(row.day, row.platform)], media))
    buffer.seek(0)
    return f"posts_{monday.isoformat()}.zip", buffer
