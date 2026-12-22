"""Upload in parts, so a big file can be sent over a weak connection and resumed.

The parts wait in ``MEDIA_DIR/.uploads/<upload id>/``; ``finish`` puts them together, checks the
size and the checksum, asks ffprobe, and makes the row. Nothing here knows an order: the file
belongs to ``owner_type`` and ``owner_id``.
"""

from __future__ import annotations

import hashlib
import json
import shutil
import uuid
from pathlib import Path
from typing import Any

from app.core.errors import AppError, NotFoundError
from app.core.history import Actor, audit
from app.core.transaction import transaction
from app.engine.tools.media import ffmpeg, store
from app.extensions import db
from app.models.media import MEDIA_ROLES, MediaFile
from app.services.company.companies import get_company, origin_for

PART_BYTES = 8 * store.MB
_PICTURE_CODECS = {"png", "mjpeg", "jpeg", "webp", "bmp", "gif", "tiff"}


def _folder(upload_id: uuid.UUID) -> Path:
    return store.inside(store.media_root() / store.UPLOADS / str(upload_id))


def _meta(upload_id: uuid.UUID, company_id: uuid.UUID) -> dict[str, Any]:
    path = _folder(upload_id) / "meta.json"
    if not path.exists():
        raise NotFoundError("We could not find this upload.", code="upload_not_found")
    meta = json.loads(path.read_text(encoding="utf-8"))
    if meta["company_id"] != str(company_id):
        raise NotFoundError("We could not find this upload.", code="upload_not_found")
    return meta


def parts_needed(size: int) -> int:
    return -(-size // PART_BYTES)


def start(
    company_id: uuid.UUID,
    *,
    name: str,
    size: int,
    owner_type: str,
    owner_id: uuid.UUID,
    role: str = "unknown",
) -> dict[str, Any]:
    """The limits are checked before one byte is sent."""
    if role not in MEDIA_ROLES:
        raise AppError("This is not a kind of file we know.", code="bad_role", status=422)
    store.folder_of(company_id, owner_type, owner_id)  # the owner kind must be allowed
    store.check_limits(company_id, size)
    upload_id = uuid.uuid4()
    folder = _folder(upload_id)
    folder.mkdir(parents=True)
    meta = {
        "company_id": str(company_id),
        "name": store.clean_name(name),
        "size": size,
        "owner_type": owner_type,
        "owner_id": str(owner_id),
        "role": role,
    }
    (folder / "meta.json").write_text(json.dumps(meta), encoding="utf-8")
    return state(company_id, upload_id)


def state(company_id: uuid.UUID, upload_id: uuid.UUID) -> dict[str, Any]:
    """What is known about the upload, and which parts have arrived."""
    meta = _meta(upload_id, company_id)
    got = sorted(int(path.stem) for path in _folder(upload_id).glob("*.part"))
    return {
        "id": upload_id,
        "name": meta["name"],
        "size": meta["size"],
        "role": meta["role"],
        "part_bytes": PART_BYTES,
        "parts_needed": parts_needed(meta["size"]),
        "parts_received": got,
    }


def put_part(company_id: uuid.UUID, upload_id: uuid.UUID, number: int, data: bytes) -> None:
    meta = _meta(upload_id, company_id)
    needed = parts_needed(meta["size"])
    if not 1 <= number <= needed:
        raise AppError(f"There is no part {number} in this file.", code="bad_part", status=422)
    if len(data) > PART_BYTES:
        raise AppError("This part is too big.", code="part_too_big", status=413)
    last = number == needed
    expected = meta["size"] - PART_BYTES * (needed - 1) if last else PART_BYTES
    if len(data) != expected:
        raise AppError(f"Part {number} has the wrong size.", code="bad_part", status=422)
    target = _folder(upload_id) / f"{number:06d}.part"
    # Written aside and renamed, so a broken connection never leaves half a part
    aside = target.with_suffix(".tmp")
    aside.write_bytes(data)
    aside.replace(target)


def finish(
    company_id: uuid.UUID,
    upload_id: uuid.UUID,
    *,
    sha256: str | None,
    actor: Actor,
) -> MediaFile:
    """Put the parts together, check them, and keep the file."""
    meta = _meta(upload_id, company_id)
    state_now = state(company_id, upload_id)
    missing = sorted(
        set(range(1, state_now["parts_needed"] + 1)) - set(state_now["parts_received"])
    )
    if missing:
        raise AppError(
            f"Part {missing[0]} has not arrived yet. Send the missing parts, then finish.",
            code="parts_missing",
            status=409,
        )
    folder = _folder(upload_id)
    whole = folder / "whole"
    digest = hashlib.sha256()
    with whole.open("wb") as out:
        for number in range(1, state_now["parts_needed"] + 1):
            data = (folder / f"{number:06d}.part").read_bytes()
            digest.update(data)
            out.write(data)
    if whole.stat().st_size != meta["size"]:
        raise AppError("The file is not the size that was announced.", code="bad_size", status=422)
    if sha256 and sha256.lower() != digest.hexdigest():
        raise AppError("The file arrived changed. Send it again.", code="bad_checksum", status=422)
    try:
        media = _keep(company_id, whole, meta, digest.hexdigest(), actor)
    finally:
        shutil.rmtree(folder, ignore_errors=True)
    return media


def add_local(
    company_id: uuid.UUID,
    path: Path,
    *,
    owner_type: str,
    owner_id: uuid.UUID,
    role: str,
    actor: Actor,
) -> MediaFile:
    """A file on this machine, with the same checks and limits (``flask media-add``)."""
    size = path.stat().st_size
    store.check_limits(company_id, size)
    if role not in MEDIA_ROLES:
        raise AppError("This is not a kind of file we know.", code="bad_role", status=422)
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while block := handle.read(store.MB):
            digest.update(block)
    meta = {
        "name": store.clean_name(path.name),
        "size": size,
        "owner_type": owner_type,
        "owner_id": str(owner_id),
        "role": role,
    }
    return _keep(company_id, path, meta, digest.hexdigest(), actor, move=False)


def kind_and_duration(found: dict[str, Any]) -> tuple[str, float | None]:
    streams = found["streams"]
    video = [
        each
        for each in streams
        if each.get("codec_type") == "video" and not each.get("disposition", {}).get("attached_pic")
    ]
    duration = found.get("format", {}).get("duration")
    seconds = float(duration) if duration not in (None, "N/A") else None
    if video:
        only_picture = (
            video[0].get("codec_name") in _PICTURE_CODECS
            and found.get("format", {}).get("format_name", "").split(",")[0]
            in {"image2", "png_pipe", "jpeg_pipe", "webp_pipe", "gif", "bmp_pipe", "tiff_pipe"}
            and not any(each.get("codec_type") == "audio" for each in streams)
        )
        return ("picture", None) if only_picture else ("video", seconds)
    if any(each.get("codec_type") == "audio" for each in streams):
        return "audio", seconds
    raise AppError(ffmpeg.NOT_READABLE, code="unreadable_media", status=422)


def _keep(
    company_id: uuid.UUID,
    source: Path,
    meta: dict[str, Any],
    sha256: str,
    actor: Actor,
    *,
    move: bool = True,
) -> MediaFile:
    found = ffmpeg.probe_json(source)
    kind, duration = kind_and_duration(found)
    with transaction():
        company = get_company(company_id)
        media = MediaFile(
            id=uuid.uuid4(),
            company_id=company_id,
            owner_type=meta["owner_type"],
            owner_id=uuid.UUID(meta["owner_id"]),
            name=meta["name"],
            role=meta["role"],
            size=meta["size"],
            sha256=sha256,
            kind=kind,
            duration=duration,
            probe=found,
            state="ready",
            data_origin=origin_for(company, actor),
        )
        db.session.add(media)
        db.session.flush()
        target = store.path_of(media)
        target.parent.mkdir(parents=True, exist_ok=True)
        if move:
            shutil.move(str(source), str(target))
        else:
            shutil.copyfile(source, target)
        audit(
            company_id,
            "media.file_added",
            actor=actor,
            target_type="media_file",
            target_id=media.id,
            details={"kind": kind, "size": media.size, "owner_type": media.owner_type},
        )
    return media
