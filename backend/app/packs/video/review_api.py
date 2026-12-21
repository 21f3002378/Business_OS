"""API of the client's review of a cut (S40-02, S40-03).

Two doors to one thing. The owner's routes need the owner's login ("Client view": the owner opens
it with the client on a call, or to see what the client sees). The public routes need only a
long random token, give access to this one review, are limited by requests an hour, take no uploads,
and are switched off until the app is online (D191)."""

from __future__ import annotations

import mimetypes
import time
import uuid
from collections import defaultdict, deque
from datetime import datetime

from flask import Blueprint, current_app, g, request, send_file
from flask_security import auth_required, current_user
from pydantic import BaseModel, ConfigDict, Field
from spectree import Response

from app.api.schemas import ErrorOut
from app.api.spec import spec
from app.core.errors import AppError
from app.core.history import Actor
from app.core.scope import company_access
from app.engine.packs import pack_required
from app.engine.tools.media import store
from app.extensions import db
from app.packs.video import cutting, pasting, reviewing
from app.packs.video.models import VideoCut, VideoReview

bp = Blueprint("video_review", __name__)
BASE = "/companies/<uuid:company_id>/video/orders/<uuid:enquiry_id>/review"
PUBLIC = "/video-review/<token>"
TAGS = ["Video"]
KEY = "video"
_ERRORS = {"HTTP_403": ErrorOut, "HTTP_404": ErrorOut, "HTTP_409": ErrorOut, "HTTP_422": ErrorOut}

# token hash -> the times of its latest requests (this process only: the link is for a few people)
_PUBLIC_ERRORS = {
    "HTTP_404": ErrorOut,
    "HTTP_409": ErrorOut,
    "HTTP_422": ErrorOut,
    "HTTP_429": ErrorOut,
}
_hits: dict[str, deque[float]] = defaultdict(deque)


class _In(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class NoteOut(BaseModel):
    id: uuid.UUID
    section: int
    at_second: float | None
    kind: str
    text: str
    heading_new: str | None
    by: str
    source: str
    state: str


class SectionOut(BaseModel):
    number: int
    title: str
    start: float | None
    end: float | None
    good: bool
    notes: list[NoteOut]


class ReviewOut(BaseModel):
    id: uuid.UUID
    round: int
    state: str
    sections: list[SectionOut]
    # What the player plays: the owner's route and the public route have their own address
    video_url: str | None
    waiting: list[int]
    # "en" or "hi": the language of the page
    language: str


class ChangeRowOut(BaseModel):
    note_id: uuid.UUID
    section: int
    section_title: str
    at_second: float | None
    kind: str
    text: str
    by: str
    source: str
    rule: str
    phrases: list[str]
    heading_new: str | None
    caption: str | None = None
    for_a_person: bool


class PanelOut(BaseModel):
    review: ReviewOut | None
    # The change list the owner sees before "Give round 2"
    changes: list[ChangeRowOut]
    link_is_on: bool
    # The client's OK was approved on the page, and waits for the owner to write it down
    may_write_ok: bool
    ok_written: bool
    rounds_left: int | None


class NoteIn(_In):
    section: int = Field(ge=1, le=50)
    at_second: float | None = Field(default=None, ge=0, le=36000)
    kind: str
    text: str = Field(default="", max_length=reviewing.LONGEST_TEXT)
    heading_new: str | None = Field(default=None, max_length=reviewing.LONGEST_HEADING)


class GoodIn(_In):
    section: int = Field(ge=1, le=50)


class RoundIn(_In):
    free: bool = False
    extra_minor: int | None = Field(default=None, ge=1, le=100_000_000)


class WordsIn(_In):
    text: str = Field(min_length=1, max_length=reviewing.LONGEST_HEADING)


class LinkOut(BaseModel):
    token: str
    expires_on: datetime
    path: str


def _actor() -> Actor:
    return Actor.for_user(current_user)


def _view(review: VideoReview, *, video_url: str | None, include_owner_notes: bool) -> ReviewOut:
    cut = db.session.get_one(VideoCut, review.cut_id)
    notes = [
        each
        for each in reviewing.notes_of(review.company_id, review.id)
        if each.state == "new" and (include_owner_notes or each.by == "client")
    ]
    sections = [
        SectionOut(
            **each,
            good=each["number"] in review.good_sections,
            notes=[
                NoteOut.model_validate(note, from_attributes=True)
                for note in notes
                if note.section == each["number"]
            ],
        )
        for each in reviewing.sections_of(cut)
    ]
    return ReviewOut(
        id=review.id,
        round=review.round,
        state=review.state,
        sections=sections,
        video_url=video_url if (cut.preview_file_id or cut.final_file_id) else None,
        waiting=reviewing.waiting_sections(review.company_id, review),
        language=str((cut.plan or {}).get("language") or "en"),
    )


def _panel(company_id: uuid.UUID, enquiry_id: uuid.UUID) -> PanelOut:
    review = reviewing.latest_review(company_id, enquiry_id)
    if review is None:
        cut = cutting.latest_cut(company_id, enquiry_id)
        ready = cut is not None and cut.state in reviewing.REVIEWABLE
        return PanelOut(
            review=None,
            changes=[],
            link_is_on=reviewing.link_is_on(),
            may_write_ok=False,
            ok_written=False,
            rounds_left=None if ready else None,
        )
    base = f"/api/v1/companies/{company_id}/video/orders/{enquiry_id}/review/video"
    cut = cutting.latest_cut(company_id, enquiry_id)
    return PanelOut(
        review=_view(review, video_url=base, include_owner_notes=True),
        changes=[ChangeRowOut(**each) for each in reviewing.change_list(company_id, review)],
        link_is_on=reviewing.link_is_on(),
        may_write_ok=review.state == "approved"
        and cut is not None
        and cut.id == review.cut_id
        and not (cut.plan or {}).get("client_ok"),
        ok_written=bool((cut.plan or {}).get("client_ok")) if cut else False,
        rounds_left=None,
    )


# --- The owner's routes -----------------------------------------------------------------------


@bp.get(BASE)
@auth_required()
@company_access(role="owner")
@pack_required(KEY)
@spec.validate(resp=Response(HTTP_200=PanelOut, **_ERRORS), tags=TAGS)
def get_review(company_id, enquiry_id):
    """The client view of the latest cut, the notes and the change list."""
    return _panel(g.company_id, enquiry_id)


@bp.post(f"{BASE}/open")
@auth_required()
@company_access(role="owner")
@pack_required(KEY)
@spec.validate(resp=Response(HTTP_200=PanelOut, **_ERRORS), tags=TAGS)
def open_review(company_id, enquiry_id):
    """Open the review of the newest cut (once for each cut)."""
    reviewing.open_review(g.company_id, enquiry_id, actor=_actor())
    return _panel(g.company_id, enquiry_id)


def _current(company_id: uuid.UUID, enquiry_id: uuid.UUID) -> VideoReview:
    review = reviewing.latest_review(company_id, enquiry_id)
    if review is None:
        raise AppError("Open the review first.", code="no_review", status=409)
    return review


@bp.post(f"{BASE}/note")
@auth_required()
@company_access(role="owner")
@pack_required(KEY)
@spec.validate(json=NoteIn, resp=Response(HTTP_200=PanelOut, **_ERRORS), tags=TAGS)
def add_note(company_id, enquiry_id):
    """A change that the owner writes for the client, marked "by owner"."""
    body: NoteIn = request.context.json
    review = _current(g.company_id, enquiry_id)
    reviewing.add_note(
        g.company_id,
        review.id,
        section=body.section,
        at_second=body.at_second,
        kind=body.kind,
        text=body.text,
        heading_new=body.heading_new,
        by="owner",
        actor=_actor(),
    )
    return _panel(g.company_id, enquiry_id)


class PasteIn(_In):
    text: str = Field(max_length=4000)


@bp.post(f"{BASE}/paste")
@auth_required()
@company_access(role="owner")
@pack_required(KEY)
@spec.validate(json=PasteIn, resp=Response(HTTP_200=PanelOut, **_ERRORS), tags=TAGS)
def paste(company_id, enquiry_id):
    """The client's message from WhatsApp, pasted. The Delivery manager sorts every comment;
    the notes come to the list as "pasted"."""
    body: PasteIn = request.context.json
    pasting.paste(g.company_id, enquiry_id, body.text, actor=_actor())
    return _panel(g.company_id, enquiry_id)


@bp.post(f"{BASE}/good")
@auth_required()
@company_access(role="owner")
@pack_required(KEY)
@spec.validate(json=GoodIn, resp=Response(HTTP_200=PanelOut, **_ERRORS), tags=TAGS)
def good(company_id, enquiry_id):
    body: GoodIn = request.context.json
    reviewing.mark_good(g.company_id, _current(g.company_id, enquiry_id).id, body.section)
    return _panel(g.company_id, enquiry_id)


@bp.post(f"{BASE}/note/<uuid:note_id>/remove")
@auth_required()
@company_access(role="owner")
@pack_required(KEY)
@spec.validate(resp=Response(HTTP_200=PanelOut, **_ERRORS), tags=TAGS)
def remove_note(company_id, enquiry_id, note_id):
    reviewing.remove_note(g.company_id, _current(g.company_id, enquiry_id).id, note_id)
    return _panel(g.company_id, enquiry_id)


@bp.post(f"{BASE}/send")
@auth_required()
@company_access(role="owner")
@pack_required(KEY)
@spec.validate(resp=Response(HTTP_200=PanelOut, **_ERRORS), tags=TAGS)
def send(company_id, enquiry_id):
    """ "Send my changes": the change list is made for the owner."""
    reviewing.send_changes(g.company_id, _current(g.company_id, enquiry_id).id, actor=_actor())
    return _panel(g.company_id, enquiry_id)


@bp.post(f"{BASE}/approve-all")
@auth_required()
@company_access(role="owner")
@pack_required(KEY)
@spec.validate(resp=Response(HTTP_200=PanelOut, **_ERRORS), tags=TAGS)
def approve_all(company_id, enquiry_id):
    reviewing.approve_all(g.company_id, _current(g.company_id, enquiry_id).id, actor=_actor())
    return _panel(g.company_id, enquiry_id)


@bp.post(f"{BASE}/words/<uuid:note_id>")
@auth_required()
@company_access(role="owner")
@pack_required(KEY)
@spec.validate(json=WordsIn, resp=Response(HTTP_200=PanelOut, **_ERRORS), tags=TAGS)
def words(company_id, enquiry_id, note_id):
    """The owner types the right words for a "wrong word" note."""
    body: WordsIn = request.context.json
    reviewing.correct_words(g.company_id, enquiry_id, note_id, body.text)
    return _panel(g.company_id, enquiry_id)


@bp.post(f"{BASE}/round")
@auth_required()
@company_access(role="owner")
@pack_required(KEY)
@spec.validate(json=RoundIn, resp=Response(HTTP_200=PanelOut, **_ERRORS), tags=TAGS)
def give_round(company_id, enquiry_id):
    """ "Give round 2". Beyond the rounds of the quote: free, or an amount for the last bill."""
    body: RoundIn = request.context.json
    reviewing.give_round(
        g.company_id, enquiry_id, actor=_actor(), free=body.free, extra_minor=body.extra_minor
    )
    return _panel(g.company_id, enquiry_id)


@bp.post(f"{BASE}/ok")
@auth_required()
@company_access(role="owner")
@pack_required(KEY)
@spec.validate(resp=Response(HTTP_200=PanelOut, **_ERRORS), tags=TAGS)
def write_ok(company_id, enquiry_id):
    """ "Write down the client's OK" (D81): the final file is made."""
    reviewing.write_ok(g.company_id, enquiry_id, actor=_actor(), user_id=current_user.id)
    return _panel(g.company_id, enquiry_id)


@bp.post(f"{BASE}/link")
@auth_required()
@company_access(role="owner")
@pack_required(KEY)
@spec.validate(resp=Response(HTTP_200=LinkOut, **_ERRORS), tags=TAGS)
def make_link(company_id, enquiry_id):
    """A new link for the client. Refused while the app is not online (D191)."""
    made = reviewing.make_link(g.company_id, _current(g.company_id, enquiry_id).id, actor=_actor())
    return LinkOut(**made, path=f"/review/{made['token']}")


def _send_preview(company_id: uuid.UUID, cut: VideoCut):
    file_id = cut.final_file_id or cut.preview_file_id
    if file_id is None:
        raise AppError("The video is not made yet.", code="not_ready", status=404)
    found = store.get_media(company_id, file_id)
    path = store.path_of(found)
    if not path.exists():
        raise AppError("The file is gone.", code="file_gone", status=404)
    mime = mimetypes.guess_type(found.name)[0] or "video/mp4"
    answer = send_file(path, mimetype=mime, conditional=True, etag=found.sha256[:32])
    answer.headers["X-Content-Type-Options"] = "nosniff"
    return answer


@bp.get(f"{BASE}/video")
@auth_required()
@company_access(role="owner")
@pack_required(KEY)
def owner_video(company_id, enquiry_id):
    """The cut that is looked at, with range requests so that the player can jump."""
    review = _current(g.company_id, enquiry_id)
    return _send_preview(g.company_id, db.session.get_one(VideoCut, review.cut_id))


# --- The public door: a token and nothing else ------------------------------------------------


def _limited(token: str) -> None:
    """At most N requests an hour for each token. The same plain refusal as a wrong token."""
    hits = _hits[reviewing.token_hash(token)]
    now = time.monotonic()
    while hits and now - hits[0] > 3600:
        hits.popleft()
    if len(hits) >= int(current_app.config.get("VIDEO_REVIEW_PER_HOUR", 120)):
        raise AppError(
            "Too many requests. Wait a moment and try again.", code="rate_limited", status=429
        )
    hits.append(now)


def _by_token(token: str) -> VideoReview:
    _limited(token)
    return reviewing.review_by_token(token)


def _public_out(review: VideoReview, token: str) -> ReviewOut:
    return _view(review, video_url=f"/api/v1/video-review/{token}/video", include_owner_notes=False)


@bp.get(PUBLIC)
@spec.validate(resp=Response(HTTP_200=ReviewOut, **_PUBLIC_ERRORS), tags=TAGS)
def public_get(token):
    """What the client sees. Nothing else of the company is reachable from here."""
    review = _by_token(token)
    if review.opened_on is None:
        from app.packs.video.reviewing import _now

        review.opened_on = _now()
        db.session.commit()
    return _public_out(review, token)


def _client_actor() -> Actor:
    return Actor.system()


@bp.post(f"{PUBLIC}/note")
@spec.validate(
    json=NoteIn,
    resp=Response(HTTP_200=ReviewOut, **_PUBLIC_ERRORS),
    tags=TAGS,
)
def public_note(token):
    body: NoteIn = request.context.json
    review = _by_token(token)
    reviewing.add_note(
        review.company_id,
        review.id,
        section=body.section,
        at_second=body.at_second,
        kind=body.kind,
        text=body.text,
        heading_new=body.heading_new,
        actor=_client_actor(),
    )
    return _public_out(db.session.get_one(VideoReview, review.id), token)


@bp.post(f"{PUBLIC}/good")
@spec.validate(
    json=GoodIn,
    resp=Response(HTTP_200=ReviewOut, **_PUBLIC_ERRORS),
    tags=TAGS,
)
def public_good(token):
    body: GoodIn = request.context.json
    review = _by_token(token)
    reviewing.mark_good(review.company_id, review.id, body.section)
    return _public_out(db.session.get_one(VideoReview, review.id), token)


@bp.post(f"{PUBLIC}/send")
@spec.validate(
    resp=Response(HTTP_200=ReviewOut, **_PUBLIC_ERRORS),
    tags=TAGS,
)
def public_send(token):
    review = _by_token(token)
    reviewing.send_changes(review.company_id, review.id, actor=_client_actor())
    return _public_out(db.session.get_one(VideoReview, review.id), token)


@bp.post(f"{PUBLIC}/approve-all")
@spec.validate(
    resp=Response(HTTP_200=ReviewOut, **_PUBLIC_ERRORS),
    tags=TAGS,
)
def public_approve(token):
    review = _by_token(token)
    reviewing.approve_all(review.company_id, review.id, actor=_client_actor())
    return _public_out(db.session.get_one(VideoReview, review.id), token)


@bp.get(f"{PUBLIC}/video")
def public_video(token):
    review = _by_token(token)
    return _send_preview(review.company_id, db.session.get_one(VideoCut, review.cut_id))
