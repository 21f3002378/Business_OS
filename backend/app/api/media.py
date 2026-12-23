"""Media files of a company: upload in parts, list, change the role, stream (sprint 37).

Owner and staff with a login may use it; the public order page has no uploads (D162).
"""

import mimetypes
import uuid
from dataclasses import asdict
from datetime import datetime
from typing import Any

from flask import Blueprint, g, request, send_file
from flask_security import auth_required, current_user
from pydantic import BaseModel, ConfigDict, Field
from spectree import Response

from app.api.schemas import ErrorOut
from app.api.spec import spec
from app.core.errors import AppError
from app.core.history import Actor
from app.core.scope import company_access
from app.engine.tools.media import consent, machines, store, uploads
from app.models.media import MEDIA_ROLES, MediaFile
from app.services.work.tasks import now_utc

bp = Blueprint("media", __name__)
TAGS = ["Media"]
BASE = "/companies/<uuid:company_id>/media"
_ERRORS = {"HTTP_403": ErrorOut, "HTTP_404": ErrorOut, "HTTP_409": ErrorOut, "HTTP_422": ErrorOut}
# What an order is called in the url and in the files table
OWNER_TYPES = ("order", "voice_consent")


class StartIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=300)
    size: int = Field(gt=0)
    owner_type: str = Field(max_length=40)
    owner_id: uuid.UUID
    role: str = "unknown"


class UploadOut(BaseModel):
    id: uuid.UUID
    name: str
    size: int
    role: str
    part_bytes: int
    parts_needed: int
    parts_received: list[int]


class FinishIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    sha256: str | None = Field(default=None, min_length=64, max_length=64)


class MediaOut(BaseModel):
    id: uuid.UUID
    name: str
    role: str
    kind: str
    size: int
    duration: float | None
    state: str
    created_at: datetime
    shape: str | None = Field(description="For example 1920x1080, for a video or a picture")
    who: str | None = Field(default=None, description="For a track or a camera: a name, or wide")


class MediaListOut(BaseModel):
    files: list[MediaOut]
    roles: list[str]


class RoleIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    role: str
    who: str | None = Field(default=None, max_length=40)


class PartOut(BaseModel):
    parts_received: list[int]


def _actor() -> Actor:
    return Actor.for_user(current_user)


def _shape(probe: dict[str, Any]) -> str | None:
    for stream in probe.get("streams", []):
        if stream.get("codec_type") == "video" and stream.get("width"):
            return f"{stream['width']}x{stream['height']}"
    return None


def _out(found: MediaFile) -> MediaOut:
    return MediaOut(
        id=found.id,
        name=found.name,
        role=found.role,
        kind=found.kind,
        size=found.size,
        duration=found.duration,
        state=found.state,
        created_at=found.created_at,
        shape=_shape(found.probe),
        who=found.attributes.get("who"),
    )


def _owner_type(value: str, owner_id: uuid.UUID | None = None) -> str:
    """One of the core's kinds of owner, or one that a pack added (a product's photos, S46-04),
    whose own check says whether this login may use it."""
    if value not in OWNER_TYPES and value not in store.owner_types():
        raise AppError("Files cannot be added to this.", code="bad_owner", status=422)
    if owner_id is not None:
        store.check_owner(g.company_id, value, owner_id, g.company_role)
    return value


@bp.post(f"{BASE}/uploads")
@auth_required()
@company_access(role="staff")
@spec.validate(json=StartIn, resp=Response(HTTP_200=UploadOut, **_ERRORS), tags=TAGS)
def start(company_id):
    """Start an upload. The size and the room of the company are checked now."""
    body: StartIn = request.context.json
    return UploadOut(
        **uploads.start(
            g.company_id,
            name=body.name,
            size=body.size,
            owner_type=_owner_type(body.owner_type, body.owner_id),
            owner_id=body.owner_id,
            role=body.role,
        )
    )


@bp.get(f"{BASE}/uploads/<uuid:upload_id>")
@auth_required()
@company_access(role="staff")
@spec.validate(resp=Response(HTTP_200=UploadOut, **_ERRORS), tags=TAGS)
def upload_state(company_id, upload_id):
    """Which parts have arrived, so a broken upload can go on."""
    return UploadOut(**uploads.state(g.company_id, upload_id))


@bp.put(f"{BASE}/uploads/<uuid:upload_id>/parts/<int:number>")
@auth_required()
@company_access(role="staff")
@spec.validate(resp=Response(HTTP_200=PartOut, **_ERRORS), tags=TAGS)
def put_part(company_id, upload_id, number):
    """One part of the file, at most 8 MB, as raw bytes."""
    request.max_content_length = uploads.PART_BYTES + 1024
    uploads.put_part(g.company_id, upload_id, number, request.get_data())
    return PartOut(parts_received=uploads.state(g.company_id, upload_id)["parts_received"])


@bp.post(f"{BASE}/uploads/<uuid:upload_id>/finish")
@auth_required()
@company_access(role="staff")
@spec.validate(json=FinishIn, resp=Response(HTTP_200=MediaOut, **_ERRORS), tags=TAGS)
def finish(company_id, upload_id):
    """Put the parts together, check the size and the checksum, and read the file."""
    body: FinishIn = request.context.json
    return _out(uploads.finish(g.company_id, upload_id, sha256=body.sha256, actor=_actor()))


@bp.get(f"{BASE}/files")
@auth_required()
@company_access(role="staff")
@spec.validate(resp=Response(HTTP_200=MediaListOut, **_ERRORS), tags=TAGS)
def index(company_id):
    """The files of one thing, oldest first: ?owner_type=order&owner_id=..."""
    owner_type = _owner_type(request.args.get("owner_type", ""))
    try:
        owner_id = uuid.UUID(request.args.get("owner_id", ""))
    except ValueError as error:
        raise AppError("Say which order.", code="bad_owner", status=422) from error
    _owner_type(owner_type, owner_id)
    found = store.files_of(g.company_id, owner_type, owner_id)
    return MediaListOut(files=[_out(each) for each in found], roles=list(MEDIA_ROLES))


@bp.patch(f"{BASE}/files/<uuid:file_id>")
@auth_required()
@company_access(role="staff")
@spec.validate(json=RoleIn, resp=Response(HTTP_200=MediaOut, **_ERRORS), tags=TAGS)
def change(company_id, file_id):
    """What the file is: main talk, extra shots, music, voice-over, logo."""
    body: RoleIn = request.context.json
    return _out(store.change_role(g.company_id, file_id, body.role, _actor(), body.who))


@bp.get(f"{BASE}/files/<uuid:file_id>/content")
@auth_required()
@company_access(role="staff")
def content(company_id, file_id):
    """The bytes, with range requests so a player can jump. Only the company's own files."""
    found = store.get_media(g.company_id, file_id)
    path = store.path_of(found)
    if not path.exists():
        raise AppError("The file is gone.", code="file_gone", status=404)
    mime = mimetypes.guess_type(found.name)[0] or "application/octet-stream"
    answer = send_file(path, mimetype=mime, conditional=True, etag=found.sha256[:32])
    answer.headers["X-Content-Type-Options"] = "nosniff"
    return answer


class AbilityOut(BaseModel):
    ability: str
    label: str
    fix: str | None = Field(default=None, description="What to do, for something it cannot do")


class MachineOut(BaseModel):
    name: str
    last_seen: datetime
    seen_lately: bool
    can: list[AbilityOut]
    cannot: list[AbilityOut]
    facts: dict[str, Any] = Field(description="Cores, memory, card, disk; never a secret")


class MachinesOut(BaseModel):
    machines: list[MachineOut]
    hint: str | None = Field(description="What to do when no machine runs")


_FACTS = ("ffmpeg", "cores", "ram_gb", "gpu", "free_disk_gb", "whisper", "whisper_models_cached")


@bp.get(f"{BASE}/machines")
@auth_required()
@company_access(role="owner")
@spec.validate(resp=Response(HTTP_200=MachinesOut, **_ERRORS), tags=TAGS)
def machine_list(company_id):
    """The media machines, what each can and cannot do, and the fix for each "cannot"."""
    known = machines.words()["abilities"]
    now = now_utc()
    found = []
    for each in machines.machines():
        facts = {key: each.info.get(key) for key in _FACTS}
        facts["elevenlabs_key"] = "yes" if each.info.get("elevenlabs_key") else "no"
        found.append(
            MachineOut(
                name=each.name,
                last_seen=each.last_seen,
                seen_lately=each.last_seen >= now - machines.SEEN_WITHIN,
                can=[AbilityOut(ability=a, label=known[a]["label"]) for a in each.can],
                cannot=[AbilityOut(**row) for row in machines.cannot(each.can)],
                facts=facts,
            )
        )
    nobody = not any(each.seen_lately for each in found)
    return MachinesOut(
        machines=found, hint=machines.words()["no_machine"]["none"] if nobody else None
    )


class ConsentOut(BaseModel):
    needed: bool = Field(description="False without the key, and for a sample company")
    agreed: bool
    version: int | None
    line: str | None = Field(description="The line the owner reads; only when the key is set")


class ConsentIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    version: int


@bp.get(f"{BASE}/elevenlabs-consent")
@auth_required()
@company_access(role="owner")
@spec.validate(resp=Response(HTTP_200=ConsentOut, **_ERRORS), tags=TAGS)
def consent_state(company_id):
    """Whether the sound may go to ElevenLabs. Nothing is shown while there is no key."""
    return ConsentOut(**asdict(consent.consent_of(g.company_id)))


@bp.put(f"{BASE}/elevenlabs-consent")
@auth_required()
@company_access(role="owner")
@spec.validate(json=ConsentIn, resp=Response(HTTP_200=ConsentOut, **_ERRORS), tags=TAGS)
def consent_give(company_id):
    """The owner says yes to the text as it is now."""
    body: ConsentIn = request.context.json
    return ConsentOut(**asdict(consent.agree(g.company_id, body.version, actor=_actor())))


@bp.delete(f"{BASE}/elevenlabs-consent")
@auth_required()
@company_access(role="owner")
@spec.validate(resp=Response(HTTP_200=ConsentOut, **_ERRORS), tags=TAGS)
def consent_take_back(company_id):
    """The owner takes the yes back."""
    return ConsentOut(**asdict(consent.withdraw(g.company_id, actor=_actor())))
