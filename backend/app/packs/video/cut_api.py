"""API of the cut of a video order (S39-09). Owner only: the owner approves and decides (D81)."""

from __future__ import annotations

import uuid
from typing import Any

from flask import Blueprint, g, request
from flask import Response as FlaskResponse
from flask_security import auth_required, current_user
from pydantic import BaseModel, ConfigDict, Field
from spectree import Response

from app.api.schemas import ErrorOut
from app.api.spec import spec
from app.core.errors import AppError
from app.core.history import Actor
from app.core.scope import company_access
from app.engine.packs import pack_required
from app.engine.tools.media import edit_list, timeline
from app.packs.video import cutting, narrated, reviewing, talks
from app.packs.video.models import VideoCut

bp = Blueprint("video_cut", __name__)
BASE = "/companies/<uuid:company_id>/video/orders/<uuid:enquiry_id>/cut"
TAGS = ["Video"]
KEY = "video"
_ERRORS = {"HTTP_403": ErrorOut, "HTTP_404": ErrorOut, "HTTP_409": ErrorOut, "HTTP_422": ErrorOut}
# What a person can take from a cut, by the state it has reached
DOWNLOADS = (
    ("video", "The video", ("rendered", "checked", "final")),
    ("srt", "Subtitles (SRT)", ("cut", "rendered", "checked", "final")),
    ("otio", "Timeline for Resolve or Premiere (OTIO)", ("cut", "rendered", "checked", "final")),
    ("edl", "Timeline as a list (EDL)", ("cut", "rendered", "checked", "final")),
    ("show_notes", "Show notes", ("cut", "rendered", "checked", "final")),
    ("chapters", "Chapters", ("cut", "rendered", "checked", "final")),
)
# Downloads that exist only when the cut holds them (a talk's notes and chapters)
_ONLY_WITH = {"show_notes": "notes", "chapters": "chapters"}
_ORDER = ("planned", "approved", "cut", "rendered", "checked", "final")


class _In(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class SectionOut(BaseModel):
    title: str
    start: float | None = None
    end: float | None = None


class CheckOut(BaseModel):
    key: str
    ok: bool
    reason: str


class DownloadOut(BaseModel):
    key: str
    label: str


class TitlesOut(BaseModel):
    title: str
    description: str
    thumbnails: list[str]
    chapters: list[SectionOut]


class ThumbnailOut(BaseModel):
    """The made thumbnail: its file, its words, who picked the frame, what code checked."""

    file_id: uuid.UUID
    text: str
    by_model: bool
    notes: list[str]
    checks: list[CheckOut]


class MomentOut(BaseModel):
    """One short clip in the plan: where it comes from in the talk, and its first words."""

    number: int
    title: str
    hook: str
    start: float | None
    end: float | None
    seconds: float
    first_words: str


class ClipOut(BaseModel):
    number: int
    title: str
    seconds: float
    state: str
    checks: list[CheckOut]
    # The clip's own file, after the final render
    file_id: uuid.UUID | None


class SpeakerOut(BaseModel):
    key: str
    name: str
    share: float


class CameraOut(BaseModel):
    file_id: uuid.UUID
    who: str
    in_step: bool
    starts_at: float | None


class NotesOut(BaseModel):
    summary: str
    points: list[str]


class TalkOut(BaseModel):
    """A talk of several people: who speaks, the cameras, the notes, the clip order."""

    how: str
    speakers: list[SpeakerOut]
    overlap_seconds: float
    may_swap: bool
    cameras: list[CameraOut]
    notes: NotesOut | None
    sound_only: bool
    clip_order_id: uuid.UUID | None


class CutOut(BaseModel):
    id: uuid.UUID
    round: int
    state: str
    plan_text: str | None
    change: str | None
    sections: list[SectionOut]
    # Short clips: the moments of the plan and the clips made from them (empty for other cuts)
    moments: list[MomentOut]
    clips: list[ClipOut]
    thumbnail: ThumbnailOut | None
    total: float | None
    checks: list[CheckOut]
    titles: TitlesOut | None
    preview_file_id: uuid.UUID | None
    final_file_id: uuid.UUID | None
    downloads: list[DownloadOut]
    # The owner may press "Make the final file" (the client review of sprint 40 comes first)
    may_make_final: bool
    final_pressed: bool
    talk: TalkOut | None = None
    # A video told by a narrated voice: the lines, the voice, the pictures of each line
    told: dict[str, Any] | None = None


class PanelOut(BaseModel):
    cut: CutOut | None


class SpeakersIn(_In):
    names: dict[str, str] = Field(min_length=1, max_length=12)


class LineIn(_In):
    text: str = Field(min_length=1, max_length=400)


class VoiceIn(_In):
    # A valid consent of the client, or none for a standard voice
    consent_id: uuid.UUID | None = None


class ChangeIn(_In):
    text: str = Field(min_length=1, max_length=cutting.LONGEST_CHANGE)


def _actor() -> Actor:
    return Actor.for_user(current_user)


def _moments(cut: VideoCut, phrases: list[Any]) -> list[MomentOut]:
    by_id = {each.id: each for each in phrases}
    made = []
    for number, each in enumerate(cut.choice.get("moments") or [], 1):
        first, last = by_id.get(each["first"]), by_id.get(each["last"])
        made.append(
            MomentOut(
                number=number,
                title=each["title"],
                hook=each.get("hook", ""),
                start=first.start if first else None,
                end=last.end if last else None,
                seconds=each["seconds"],
                first_words=" ".join(first.text.split()[:12]) if first else "",
            )
        )
    return made


def _thumbnail(cut: VideoCut) -> ThumbnailOut | None:
    made = (cut.titles or {}).get("thumbnail") or {}
    if not made.get("file_id"):
        return None
    return ThumbnailOut(
        file_id=made["file_id"],
        text=made.get("text", ""),
        by_model=bool(made.get("by_model")),
        notes=list(made.get("notes") or []),
        checks=[CheckOut(**line) for line in made.get("checks") or []],
    )


def _clips(cut: VideoCut) -> list[ClipOut]:
    from app.packs.video.clip_jobs import clips_of

    return [
        ClipOut(
            number=each.number,
            title=each.title,
            seconds=each.seconds,
            state=each.state,
            checks=[CheckOut(**line) for line in each.checks or []],
            file_id=each.final_file_id,
        )
        for each in clips_of(cut.company_id, cut.id)
    ]


def _out(cut: VideoCut) -> CutOut:
    built = cut.edit_list or {}
    sections = built.get("sections") or [
        {"title": each["title"]} for each in cut.choice.get("sections", [])
    ]
    reached = _ORDER.index(cut.state)
    titles = cut.titles or {}
    return CutOut(
        id=cut.id,
        round=cut.round,
        state=cut.state,
        plan_text=(cut.plan or {}).get("text"),
        change=(cut.plan or {}).get("change"),
        sections=[SectionOut(**each) for each in sections],
        moments=_moments(cut, cutting.phrases_of_main(cut.company_id, cut.enquiry_id))
        if cut.choice.get("moments")
        else [],
        clips=_clips(cut) if cut.choice.get("moments") else [],
        thumbnail=_thumbnail(cut),
        total=built.get("total"),
        checks=[CheckOut(**each) for each in cut.checks or []],
        titles=TitlesOut(**titles) if titles.get("title") else None,
        preview_file_id=cut.preview_file_id,
        final_file_id=cut.final_file_id,
        downloads=[
            DownloadOut(key=key, label=label)
            for key, label, states in DOWNLOADS
            if cut.state in states
            and (key != "video" or cut.preview_file_id or cut.final_file_id)
            and (key not in _ONLY_WITH or _holds(cut, _ONLY_WITH[key]))
        ],
        may_make_final=cut.state == "checked" and not cut.final_file_id,
        final_pressed=reached >= _ORDER.index("final")
        or bool((cut.plan or {}).get("final_pressed")),
        talk=found if (found := talks.panel(cut)) else None,
        told=narrated.panel(cut),
    )


def _holds(cut, what: str) -> bool:
    if what == "notes":
        return bool((cut.titles or {}).get("notes"))
    return bool((cut.edit_list or {}).get("talk") and (cut.choice or {}).get("sections"))


def _panel(company_id: uuid.UUID, enquiry_id: uuid.UUID) -> PanelOut:
    cut = cutting.latest_cut(company_id, enquiry_id)
    return PanelOut(cut=_out(cut) if cut else None)


@bp.get(BASE)
@auth_required()
@company_access(role="owner")
@pack_required(KEY)
@spec.validate(resp=Response(HTTP_200=PanelOut, **_ERRORS), tags=TAGS)
def get_cut(company_id, enquiry_id):
    """The latest cut of an order: the plan, the checks, the downloads, the titles."""
    return _panel(g.company_id, enquiry_id)


@bp.post(f"{BASE}/approve")
@auth_required()
@company_access(role="owner")
@pack_required(KEY)
@spec.validate(resp=Response(HTTP_200=PanelOut, **_ERRORS), tags=TAGS)
def approve(company_id, enquiry_id):
    """The owner presses Approve: the cut may be made."""
    cutting.approve_plan(g.company_id, enquiry_id, actor=_actor())
    return _panel(g.company_id, enquiry_id)


@bp.post(f"{BASE}/change")
@auth_required()
@company_access(role="owner")
@pack_required(KEY)
@spec.validate(json=ChangeIn, resp=Response(HTTP_200=PanelOut, **_ERRORS), tags=TAGS)
def change(company_id, enquiry_id):
    """One sentence from the owner: Ishaan plans again with it. It approves nothing."""
    body: ChangeIn = request.context.json
    cutting.change_plan(g.company_id, enquiry_id, body.text, actor=_actor())
    return _panel(g.company_id, enquiry_id)


@bp.put(f"{BASE}/speakers")
@auth_required()
@company_access(role="owner")
@pack_required(KEY)
@spec.validate(json=SpeakersIn, resp=Response(HTTP_200=PanelOut, **_ERRORS), tags=TAGS)
def name_speakers(company_id, enquiry_id):
    """The owner says who is who, while the plan waits. It approves nothing."""
    body: SpeakersIn = request.context.json
    talks.swap_names(g.company_id, enquiry_id, body.names, actor=_actor())
    return _panel(g.company_id, enquiry_id)


@bp.put(f"{BASE}/lines/<line_id>")
@auth_required()
@company_access(role="owner")
@pack_required(KEY)
@spec.validate(json=LineIn, resp=Response(HTTP_200=PanelOut, **_ERRORS), tags=TAGS)
def edit_line(company_id, enquiry_id, line_id):
    """The owner edits one line of the script while it waits. It approves nothing."""
    body: LineIn = request.context.json
    narrated.edit_line(g.company_id, enquiry_id, line_id, body.text, actor=_actor())
    return _panel(g.company_id, enquiry_id)


@bp.put(f"{BASE}/voice")
@auth_required()
@company_access(role="owner")
@pack_required(KEY)
@spec.validate(json=VoiceIn, resp=Response(HTTP_200=PanelOut, **_ERRORS), tags=TAGS)
def choose_voice(company_id, enquiry_id):
    """The owner picks the voice while the script waits: a valid consent, or a standard voice."""
    body: VoiceIn = request.context.json
    narrated.choose_voice(g.company_id, enquiry_id, body.consent_id, actor=_actor())
    return _panel(g.company_id, enquiry_id)


@bp.get(f"{BASE}/shot/<shot_id>")
@auth_required()
@company_access(role="owner")
@pack_required(KEY)
def shot_picture(company_id, enquiry_id, shot_id):
    """The small picture of one shot, for the page."""
    from flask import send_file

    found = narrated.shot_path(g.company_id, enquiry_id, shot_id)
    if found is None:
        raise AppError("There is no such picture.", code="no_shot", status=404)
    return send_file(found, mimetype="image/jpeg")


@bp.post(f"{BASE}/final")
@auth_required()
@company_access(role="owner")
@pack_required(KEY)
@spec.validate(resp=Response(HTTP_200=PanelOut, **_ERRORS), tags=TAGS)
def make_final(company_id, enquiry_id):
    """The owner presses "Make the final file": the full-size render may begin."""
    cutting.press_final(g.company_id, enquiry_id, actor=_actor())
    return _panel(g.company_id, enquiry_id)


def _text_file(name: str, text: str, mime: str) -> FlaskResponse:
    return FlaskResponse(
        text,
        mimetype=mime,
        headers={"Content-Disposition": f'attachment; filename="{name}"'},
    )


@bp.get(f"{BASE}/download/<kind>")
@auth_required()
@company_access(role="owner")
@pack_required(KEY)
def download(company_id, enquiry_id, kind):
    """The subtitles and the timelines of the latest cut. The video comes from the media files."""
    if kind == "notes":
        return _text_file(
            "delivery-notes.txt",
            reviewing.delivery_notes(g.company_id, enquiry_id),
            "text/plain",
        )
    cut = cutting.latest_cut(g.company_id, enquiry_id)
    built: dict[str, Any] = (cut.edit_list or {}) if cut else {}
    if cut is None or not built.get("ranges"):
        raise AppError("There is no cut to take yet.", code="no_cut", status=404)
    if kind in ("show_notes", "chapters"):
        text = talks.notes_text(cut) if kind == "show_notes" else talks.chapters_text(cut)
        if not text:
            raise AppError("There is nothing of this to take yet.", code="no_cut", status=404)
        return _text_file(f"{kind.replace('_', '-')}.txt", text, "text/plain")
    if kind == "srt":
        return _text_file("cut.srt", edit_list.to_srt(built["captions"]), "application/x-subrip")
    if kind == "edl":
        return _text_file("cut.edl", timeline.to_edl(built, title="Cut"), "text/plain")
    if kind == "otio":
        try:
            text = timeline.to_otio(
                built, title="Cut", music_name="music" if built.get("music") else None
            )
        except ImportError:
            raise AppError(
                "The timeline file needs a package that is not here. Take the EDL.",
                code="no_otio",
                status=409,
            ) from None
        return _text_file("cut.otio", text, "application/json")
    raise AppError("There is no such download.", code="not_found", status=404)
