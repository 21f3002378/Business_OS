"""Tables of the video pack, all prefixed ``video_`` (decision D74)."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import DateTime, ForeignKey, Index, String, Text, false, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.extensions import db
from app.models.base import CompanyScoped, check_enum, jsonb_column, sequence_column

DOUBT_SOURCES = ("code", "editor")
# found: written down; asked: the owner pressed "I sent it"; answered: the client's answer was used
DOUBT_STATES = ("found", "asked", "answered")
MESSAGE_KINDS = ("ask", "note")


class VideoDoubt(CompanyScoped, db.Model):
    """One doubt about a video order: a question for the client, its choices and a default."""

    __tablename__ = "video_doubts"
    __table_args__ = (Index("ix_video_doubts_order", "company_id", "enquiry_id"),)

    seq: Mapped[int] = sequence_column()
    enquiry_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("cw_enquiries.id"), nullable=False)
    key: Mapped[str] = mapped_column(String(40), nullable=False)
    source: Mapped[str] = mapped_column(check_enum("video_doubt_source", *DOUBT_SOURCES))
    # The numbered phrases that it is about, like ["P012", "P029"]
    about: Mapped[list[str]] = mapped_column(
        JSONB, nullable=False, default=list, server_default=text("'[]'::jsonb")
    )
    question: Mapped[str] = mapped_column(Text, nullable=False)
    # [{"key", "label"}]
    choices: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, nullable=False, default=list)
    default: Mapped[str] = mapped_column(String(40), nullable=False)
    answer: Mapped[str | None] = mapped_column(String(40))
    state: Mapped[str] = mapped_column(
        check_enum("video_doubt_state", *DOUBT_STATES), nullable=False, default="found"
    )
    asked_on: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    answered_on: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # The answer is the default because the client did not answer in time
    defaulted: Mapped[bool] = mapped_column(nullable=False, default=False, server_default=false())
    # The owner pressed "Use these answers" after reading the pasted answer
    answer_checked: Mapped[bool] = mapped_column(
        nullable=False, default=False, server_default=false()
    )
    # What the client's answer was read as, shown to the owner before it is used
    proposed: Mapped[str | None] = mapped_column(String(40))
    detail: Mapped[dict[str, Any]] = jsonb_column()


class VideoDoubtMessage(CompanyScoped, db.Model):
    """What Support wrote to the client about the doubts: one question message, later a note."""

    __tablename__ = "video_doubt_messages"

    seq: Mapped[int] = sequence_column()
    enquiry_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("cw_enquiries.id"), nullable=False)
    kind: Mapped[str] = mapped_column(check_enum("video_doubt_message_kind", *MESSAGE_KINDS))
    text: Mapped[str] = mapped_column(Text, nullable=False)
    # The owner pressed "I sent it" at this moment (D103): until then nothing was sent
    sent_on: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # The client's answer, pasted by the owner
    answer_text: Mapped[str | None] = mapped_column(Text)


CUT_STATES = ("planned", "approved", "cut", "rendered", "checked", "final")


class VideoCut(CompanyScoped, db.Model):
    """One cut of a video order: the plan, then the edit list, the preview and the final file.

    A new round (the owner changed the plan, a check failed, the client asked for changes) is a
    new row with the next ``round``; the old ones stay."""

    __tablename__ = "video_cuts"
    __table_args__ = (Index("ix_video_cuts_order", "company_id", "enquiry_id", "round"),)

    seq: Mapped[int] = sequence_column()
    enquiry_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("cw_enquiries.id"), nullable=False)
    round: Mapped[int] = mapped_column(nullable=False, default=1)
    # The edit list changes inside a round (a retry after a red check): its version counts up
    version: Mapped[int] = mapped_column(nullable=False, default=1)
    state: Mapped[str] = mapped_column(
        check_enum("video_cut_state", *CUT_STATES), nullable=False, default="planned"
    )
    # Ishaan's plan in sentences, and what the owner said when asking for a change
    plan: Mapped[dict[str, Any]] = jsonb_column()
    # What was chosen: {"keep": [...], "cut": {...}, "sections": [...]}
    choice: Mapped[dict[str, Any]] = jsonb_column()
    edit_list: Mapped[dict[str, Any]] = jsonb_column()
    # The checklist of media.check: [{"key", "ok", "reason"}]
    checks: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONB, nullable=False, default=list, server_default=text("'[]'::jsonb")
    )
    # Title, description, chapters, thumbnail texts
    titles: Mapped[dict[str, Any]] = jsonb_column()
    preview_file_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("media_files.id"))
    final_file_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("media_files.id"))


CLIP_STATES = ("built", "reframed", "rendered", "checked", "final")


class VideoClip(CompanyScoped, db.Model):
    """One short clip of a cut (S41-06): the moment, its edit list, where the frame is cropped,
    its checks and its own final file. Never deleted: a new round makes new rows."""

    __tablename__ = "video_clips"
    __table_args__ = (Index("ix_video_clips_cut", "company_id", "cut_id", "number"),)

    seq: Mapped[int] = sequence_column()
    cut_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("video_cuts.id"), nullable=False)
    number: Mapped[int] = mapped_column(nullable=False)
    first: Mapped[str] = mapped_column(String(32), nullable=False)
    last: Mapped[str] = mapped_column(String(32), nullable=False)
    drop: Mapped[list[str]] = mapped_column(
        JSONB, nullable=False, default=list, server_default=text("'[]'::jsonb")
    )
    title: Mapped[str] = mapped_column(Text, nullable=False)
    hook: Mapped[str] = mapped_column(Text, nullable=False, default="", server_default="")
    seconds: Mapped[float] = mapped_column(nullable=False, default=0)
    edit_list: Mapped[dict[str, Any]] = jsonb_column()
    # The crop plan of media.faces, by source file
    reframe: Mapped[dict[str, Any]] = jsonb_column()
    checks: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONB, nullable=False, default=list, server_default=text("'[]'::jsonb")
    )
    state: Mapped[str] = mapped_column(
        check_enum("video_clip_state", *CLIP_STATES), nullable=False, default="built"
    )
    final_file_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("media_files.id"))
    cover_file_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("media_files.id"))


REVIEW_STATES = ("open", "sent", "answered", "approved")
NOTE_KINDS = ("cut_this", "keep_more", "words_wrong", "sound", "picture", "heading", "other")
NOTE_BY = ("client", "owner")
NOTE_SOURCES = ("page", "pasted")
# new: just written; given: round 2 was given with it; removed: taken back (nothing is deleted)
NOTE_STATES = ("new", "given", "removed")


class VideoReview(CompanyScoped, db.Model):
    """The client's look at one cut: a round of review, with its link."""

    __tablename__ = "video_reviews"
    __table_args__ = (Index("ix_video_reviews_order", "company_id", "enquiry_id", "round"),)

    seq: Mapped[int] = sequence_column()
    enquiry_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("cw_enquiries.id"), nullable=False)
    cut_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("video_cuts.id"), nullable=False)
    round: Mapped[int] = mapped_column(nullable=False, default=1)
    state: Mapped[str] = mapped_column(
        check_enum("video_review_state", *REVIEW_STATES), nullable=False, default="open"
    )
    # Only the hash of the link's token is kept; the token itself is shown once (D191)
    token_hash: Mapped[str | None] = mapped_column(String(64), unique=True)
    link_expires_on: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    opened_on: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    answered_on: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Sections the client marked "Looks good": [section number, ...]
    good_sections: Mapped[list[int]] = mapped_column(
        JSONB, nullable=False, default=list, server_default=text("'[]'::jsonb")
    )


class VideoReviewNote(CompanyScoped, db.Model):
    """One change the client (or the owner, for the client) wants, at one second of a section."""

    __tablename__ = "video_review_notes"
    __table_args__ = (Index("ix_video_review_notes_review", "company_id", "review_id"),)

    seq: Mapped[int] = sequence_column()
    review_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("video_reviews.id"), nullable=False)
    section: Mapped[int] = mapped_column(nullable=False)
    # Seconds in the made video
    at_second: Mapped[float | None] = mapped_column()
    kind: Mapped[str] = mapped_column(check_enum("video_note_kind", *NOTE_KINDS))
    text: Mapped[str] = mapped_column(Text, nullable=False, default="")
    heading_new: Mapped[str | None] = mapped_column(String(120))
    by: Mapped[str] = mapped_column(check_enum("video_note_by", *NOTE_BY), default="client")
    source: Mapped[str] = mapped_column(
        check_enum("video_note_source", *NOTE_SOURCES), default="page"
    )
    state: Mapped[str] = mapped_column(
        check_enum("video_note_state", *NOTE_STATES), nullable=False, default="new"
    )


CONSENT_STATES = ("recorded", "valid", "withdrawn")
CONSENT_LANGUAGES = ("en", "hi")


class VoiceConsent(CompanyScoped, db.Model):
    """A speaker's consent to a copy of their voice, for one client's videos (D188, D241).
    Never deleted: a withdrawal is a state, and the row stays as the proof."""

    __tablename__ = "video_voice_consents"
    __table_args__ = (Index("ix_video_voice_consents_contact", "company_id", "contact_id"),)

    seq: Mapped[int] = sequence_column()
    contact_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("contacts.id"), nullable=False)
    speaker_name: Mapped[str] = mapped_column(String(80), nullable=False)
    language: Mapped[str] = mapped_column(check_enum("video_consent_language", *CONSENT_LANGUAGES))
    text_version: Mapped[int] = mapped_column(nullable=False)
    # The sentence as it was shown and read, with the names filled in
    text: Mapped[str] = mapped_column(Text, nullable=False)
    scope: Mapped[str] = mapped_column(
        check_enum("video_consent_scope", "client_videos"),
        nullable=False,
        default="client_videos",
    )
    # recorded: waiting for the owner's press; valid: the owner listened and pressed; withdrawn
    state: Mapped[str] = mapped_column(
        check_enum("video_consent_state", *CONSENT_STATES), nullable=False, default="recorded"
    )
    recording_file_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("media_files.id"))
    sample_file_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("media_files.id"))
    # The share of the sentence's words found in the recording, when a machine could write words
    words_heard: Mapped[float | None] = mapped_column()
    checked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    withdrawn_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    withdrawn_why: Mapped[str | None] = mapped_column(Text)
