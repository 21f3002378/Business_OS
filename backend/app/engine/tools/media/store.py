"""Where the media files of a company are kept, and when they are deleted.

Paths are ``MEDIA_DIR/<company>/<owner_type>/<owner_id>/<file id>.<ext>``. A name that a client
sent is never used as a path, and nothing is ever written outside ``MEDIA_DIR``.
"""

from __future__ import annotations

import re
import shutil
import uuid
from collections.abc import Callable
from datetime import datetime, timedelta
from pathlib import Path

from flask import current_app
from sqlalchemy import func, select

from app.config import BACKEND_DIR
from app.core.errors import AppError, NotFoundError
from app.core.history import Actor, audit, emit_event
from app.core.scope import scoped
from app.core.transaction import transaction
from app.extensions import db
from app.models.media import MEDIA_ROLES, MediaFile

MB = 1024 * 1024
GB = 1024 * MB
_PART = re.compile(r"^[a-z0-9_]{1,40}$")
_EXT = re.compile(r"^[a-z0-9]{1,5}$")
UPLOADS = ".uploads"
# The owner is told this many days before a file that stayed open too long is deleted
WARN_DAYS = 7


def media_root() -> Path:
    """The folder of all media files; a relative ``MEDIA_DIR`` starts in the backend folder."""
    root = Path(current_app.config["MEDIA_DIR"])
    return (root if root.is_absolute() else BACKEND_DIR / root).resolve()


def inside(path: Path) -> Path:
    """The path itself, or an error if it is outside the media folder."""
    resolved = path.resolve()
    if not resolved.is_relative_to(media_root()):
        raise AppError("That file name is not allowed.", code="bad_path", status=400)
    return resolved


def clean_name(name: str) -> str:
    """The name for people to read: no folders, no control characters, not too long."""
    last = re.split(r"[\\/]", name.strip())[-1]
    last = re.sub(r"[\x00-\x1f]", "", last).strip(". ")
    return last[:200] or "file"


def extension_of(name: str) -> str:
    suffix = Path(clean_name(name)).suffix.lower().lstrip(".")
    return suffix if _EXT.match(suffix) else "bin"


def path_of(media: MediaFile) -> Path:
    return folder_of(media.company_id, media.owner_type, media.owner_id) / (
        f"{media.id}.{extension_of(media.name)}"
    )


def derived_dir(media: MediaFile) -> Path:
    """What is made from a file (a small copy, the sound, pictures) lives beside it."""
    return path_of(media).parent / "derived" / str(media.id)


def folder_of(company_id: uuid.UUID, owner_type: str, owner_id: uuid.UUID) -> Path:
    if not _PART.match(owner_type):
        raise AppError("That kind of owner is not allowed.", code="bad_path", status=400)
    return inside(media_root() / str(company_id) / owner_type / str(owner_id))


def company_bytes(company_id: uuid.UUID) -> int:
    return db.session.scalar(
        select(func.coalesce(func.sum(MediaFile.size), 0)).where(MediaFile.company_id == company_id)
    )


def check_limits(company_id: uuid.UUID, size: int) -> None:
    """Before an upload starts: the file is not too big and the company has room."""
    config = current_app.config
    if size <= 0:
        raise AppError("This file is empty.", code="empty_file", status=422)
    most = config["MEDIA_MAX_FILE_MB"]
    if size > most * MB:
        raise AppError(
            f"This file is too big. The most for one file is {most} MB.",
            code="file_too_big",
            status=413,
        )
    room = config["MEDIA_MAX_COMPANY_GB"] * GB
    if company_bytes(company_id) + size > room:
        raise AppError(
            f"There is no room for this file: a company may keep {config['MEDIA_MAX_COMPANY_GB']}"
            " GB. Delete files you do not need.",
            code="no_room",
            status=413,
        )


def delete_for(owner_type: str, owner_id: uuid.UUID, actor: Actor, *, company_id: uuid.UUID) -> int:
    """Delete the files of a thing: rows and bytes. Each one is audited."""
    rows = list(
        db.session.scalars(
            scoped(MediaFile, company_id).where(
                MediaFile.owner_type == owner_type, MediaFile.owner_id == owner_id
            )
        )
    )
    with transaction():
        for each in rows:
            _delete(each, actor, "owner_deleted")
    shutil.rmtree(folder_of(company_id, owner_type, owner_id), ignore_errors=True)
    return len(rows)


def _delete(media: MediaFile, actor: Actor, why: str) -> None:
    path_of(media).unlink(missing_ok=True)
    shutil.rmtree(derived_dir(media), ignore_errors=True)
    audit(
        media.company_id,
        "media.file_deleted",
        actor=actor,
        target_type="media_file",
        target_id=media.id,
        details={"why": why, "size": media.size, "owner_type": media.owner_type},
    )
    db.session.delete(media)


# A pack can say that a file of its own kind of owner is still needed, so the daily clean-up does
# not warn about it or delete it for being "open too long" (a consent's recording, D241).
_KEEPERS: dict[str, Callable[[MediaFile], bool]] = {}


def register_keeper(owner_type: str, still_needed: Callable[[MediaFile], bool]) -> None:
    _KEEPERS[owner_type] = still_needed


# More kinds of owner that a pack adds (a product's photos, S46-04), each with its check:
# check(company_id, owner_id, company_role) raises when files may not be added to or read of it
_OWNERS: dict[str, Callable[[uuid.UUID, uuid.UUID, str], None]] = {}


def register_owner_type(
    owner_type: str, check: Callable[[uuid.UUID, uuid.UUID, str], None]
) -> None:
    if not _PART.match(owner_type):
        raise ValueError(f"{owner_type!r} cannot be a kind of owner.")
    _OWNERS[owner_type] = check


def owner_types() -> tuple[str, ...]:
    return tuple(_OWNERS)


def check_owner(company_id: uuid.UUID, owner_type: str, owner_id: uuid.UUID, role: str) -> None:
    """A kind of owner that a pack added: its own check. The core's own kinds need none."""
    check = _OWNERS.get(owner_type)
    if check is not None:
        check(company_id, owner_id, role)


def _kept(media: MediaFile) -> bool:
    reader = _KEEPERS.get(media.owner_type)
    return bool(reader and reader(media))


def clean_up(now: datetime, *, actor: Actor | None = None) -> dict[str, int]:
    """Once a day: files past ``keep_until``, files of things open too long, and orphans."""
    actor = actor or Actor.system()
    counts = {"expired": 0, "warned": 0, "too_old": 0, "orphans": 0}
    oldest = now - timedelta(days=current_app.config["MEDIA_MAX_DAYS_OPEN"])
    with transaction():
        for media in db.session.scalars(select(MediaFile).where(MediaFile.keep_until <= now)):
            _delete(media, actor, "keep_until_passed")
            counts["expired"] += 1
        for media in db.session.scalars(
            select(MediaFile).where(MediaFile.keep_until.is_(None), MediaFile.created_at <= oldest)
        ):
            if _kept(media):
                continue
            # Never deleted by surprise: the owner is told first, and the file waits a week more
            warned = media.attributes.get("warned_on")
            if warned is None:
                media.attributes = {**media.attributes, "warned_on": now.isoformat()}
                audit(
                    media.company_id,
                    "media.deletion_soon",
                    actor=actor,
                    target_type="media_file",
                    target_id=media.id,
                    details={"in_days": WARN_DAYS, "name": media.name},
                )
                emit_event(media.company_id, "media.deletion_soon", {"id": media.id})
                counts["warned"] += 1
            elif datetime.fromisoformat(warned) <= now - timedelta(days=WARN_DAYS):
                _delete(media, actor, "open_too_long")
                counts["too_old"] += 1
    counts["orphans"] = _remove_orphans()
    return counts


def _remove_orphans() -> int:
    """Files in the folder that no row knows (a broken upload, a deleted company)."""
    root = media_root()
    if not root.exists():
        return 0
    known = {str(file_id) for file_id in db.session.scalars(select(MediaFile.id))}
    gone = 0
    for path in root.glob("*/*/*/*"):
        if UPLOADS in path.parts[len(root.parts) :]:
            continue
        if path.is_file() and path.stem not in known:
            path.unlink(missing_ok=True)
            gone += 1
    return gone


def get_media(company_id: uuid.UUID, file_id: uuid.UUID) -> MediaFile:
    found = db.session.scalar(scoped(MediaFile, company_id).where(MediaFile.id == file_id))
    if found is None:
        raise NotFoundError("We could not find this file.", code="file_not_found")
    return found


def files_of(company_id: uuid.UUID, owner_type: str, owner_id: uuid.UUID) -> list[MediaFile]:
    query = scoped(MediaFile, company_id).where(
        MediaFile.owner_type == owner_type, MediaFile.owner_id == owner_id
    )
    return list(db.session.scalars(query.order_by(MediaFile.created_at, MediaFile.id)))


WHO_LONGEST = 40


def change_role(
    company_id: uuid.UUID,
    file_id: uuid.UUID,
    role: str,
    actor: Actor,
    who: str | None = None,
) -> MediaFile:
    """The role of a file and, for a track or a camera, who it is (a name, or ``wide``)."""
    if role not in MEDIA_ROLES:
        raise AppError("This is not a kind of file we know.", code="bad_role", status=422)
    who = (who or "").strip()
    if len(who) > WHO_LONGEST:
        raise AppError("A name may have at most 40 letters.", code="bad_who", status=422)
    with transaction():
        media = get_media(company_id, file_id)
        before, media.role = media.role, role
        if who:
            media.attributes = {**media.attributes, "who": who}
        elif role not in ("track", "camera") and "who" in media.attributes:
            media.attributes = {k: v for k, v in media.attributes.items() if k != "who"}
        audit(
            company_id,
            "media.role_changed",
            actor=actor,
            target_type="media_file",
            target_id=media.id,
            details={"from": before, "to": role, **({"who": who} if who else {})},
        )
    return media
