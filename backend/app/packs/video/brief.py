"""The brief of a video order, read as facts for a workflow's conditions (S38-08).

The facts are plain values: the kind and what the client chose. A field that is not there is not
a fact, and a kind that nobody can read is "unknown" (a person decides, never a guess)."""

from __future__ import annotations

import uuid
from collections.abc import Mapping
from typing import Any

from app.engine.abilities.pick_picture import KEY as PICK_PICTURE
from app.engine.tools.jobs import Fact
from app.engine.tools.media.thumbs import thumb_data
from app.engine.workflows import holds_ability
from app.packs.client_work.orders import order_of
from app.packs.video.kinds import get_kind

# The fields that tell the edit what to do; each is a fact of the same name when it is set
BRIEF_FIELDS = (
    "pace",
    "captions",
    "captions_language",
    "voice",
    "zoom_on_cuts",
    "remove_mistakes",
    "shorts_count",
    "shorts_from",
    "speakers_count",
    "sound_only",
    "track_per_person",
    "clips_count",
    "narrator",
    "narration_language",
    "rights_ok",
    "music",
    "length",
    "show_notes",
)


def kind_of(details: Mapping[str, Any]) -> str:
    """The kind of video: from the new field, else from the old "what" of the first form."""
    for key in ("kind", "what"):
        found = get_kind(str((details.get(key) or {}).get("value") or ""))
        if found:
            return found.key
    return "unknown"


def brief_facts(company_id: uuid.UUID, subject: Mapping[str, str]) -> dict[str, Fact]:
    """What the workflow's conditions read about the order of ``subject["enquiry_id"]``."""
    order = order_of(company_id, uuid.UUID(subject["enquiry_id"]))
    details = order.details if order else {}
    kind = kind_of(details)
    chosen = get_kind(kind)
    facts: dict[str, Fact] = {
        "kind": kind,
        "has_workflow": bool(chosen and chosen.workflow),
    }
    for key in BRIEF_FIELDS:
        value = (details.get(key) or {}).get("value")
        if value in (None, "", []):
            continue
        facts[key] = value if isinstance(value, (bool, int, str, list)) else str(value)
    # A talk of several people (S42): these are always known, so a condition never needs help
    if chosen and chosen.talk:
        talk = chosen.talk
        for key, empty in (
            (talk.clips_field, 0),
            (talk.notes_field, False),
            (talk.tracks_field, False),
            (talk.sound_only_field, False),
        ):
            facts.setdefault(key, empty)
    # The thumbnail (S41-09): always known, so a condition on them never needs help
    facts["wants_thumbnail"] = wants_thumbnail(details)
    facts["picture_picker_held"] = holds_ability(company_id, PICK_PICTURE)
    return facts


def wants_thumbnail(details: Mapping[str, Any]) -> bool:
    """The brief's field of extras (named in ``thumbnail.json``) holds the thumbnail."""
    brief = thumb_data()["brief"]
    value = (details.get(brief["field"]) or {}).get("value")
    chosen = value if isinstance(value, list) else str(value or "").replace(",", " ").split()
    return brief["option"] in [str(each).strip() for each in chosen]
