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
from app.packs.video import cutting, reviewing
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
)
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


class CutOut(BaseModel):
    id: uuid.UUID
    round: int
    state: str
    plan_text: str | None
    change: str | None
    sections: list[SectionOut]
    total: float | None
    checks: list[CheckOut]
    titles: TitlesOut | None
    preview_file_id: uuid.UUID | None
    final_file_id: uuid.UUID | None
    downloads: list[DownloadOut]
    # The owner may press "Make the final file" (the client review of sprint 40 comes first)
    may_make_final: bool
    final_pressed: bool


class PanelOut(BaseModel):
    cut: CutOut | None


class ChangeIn(_In):
    text: str = Field(min_length=1, max_length=cutting.LONGEST_CHANGE)


def _actor() -> Actor:
    return Actor.for_user(current_user)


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
        total=built.get("total"),
        checks=[CheckOut(**each) for each in cut.checks or []],
        titles=TitlesOut(**titles) if titles.get("title") else None,
        preview_file_id=cut.preview_file_id,
        final_file_id=cut.final_file_id,
        downloads=[
            DownloadOut(key=key, label=label)
            for key, label, states in DOWNLOADS
            if cut.state in states and (key != "video" or cut.preview_file_id or cut.final_file_id)
        ],
        may_make_final=cut.state == "checked" and not cut.final_file_id,
        final_pressed=reached >= _ORDER.index("final")
        or bool((cut.plan or {}).get("final_pressed")),
    )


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
