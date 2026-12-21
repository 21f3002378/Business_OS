"""Where the Video editor's work goes (S38-06): the doubts of a video order.

The editor reads the numbered phrases and the brief and chooses doubts from a list. Code finds
the doubts that can be measured and writes every question from data; the model's picks are only
kinds and phrase numbers (D31, D122)."""

from __future__ import annotations

import uuid
from typing import Any

from app.core.history import Actor
from app.core.task_kinds import TaskContext
from app.engine.tools.receivers import Receiver
from app.packs.video import finding

DOUBTS = "video.doubts"
# The words of the brief that the editor reads, in order
BRIEF_KEYS = ("kind", "length", "pace", "must_keep", "must_cut", "captions", "voice", "music")


def _enquiry_id(context: TaskContext) -> uuid.UUID:
    return uuid.UUID(str(context.input["enquiry_id"]))


def _actor(context: TaskContext) -> Actor:
    return Actor(kind="member", id=str(context.member_id))


def brief_words(material: finding.Material) -> str:
    said = []
    for key in BRIEF_KEYS:
        value = material.value(key)
        if value not in (None, "", []):
            text = ", ".join(value) if isinstance(value, list) else str(value)
            said.append(f"{key.replace('_', ' ')}: {text.replace('_', ' ')}")
    return "; ".join(said)


def _gather(context: TaskContext, settings: Any) -> dict[str, Any] | None:
    material = finding.material_of(context.company_id, _enquiry_id(context))
    things = [
        {
            "id": each.id,
            # Private text never goes to a model (S37-07): it is already marked
            "text": "(hidden)" if each.marks.get("private") else each.text,
        }
        for each in material.phrases
    ]
    return {"things": things, "about": brief_words(material)}


def _keep(context: TaskContext, settings: Any, result: dict[str, Any]) -> dict[str, Any]:
    enquiry_id = _enquiry_id(context)
    material = finding.material_of(context.company_id, enquiry_id)
    by_code = finding.find_code_doubts(material)
    by_editor = finding.found_from_picks(material, result.get("picks", []))
    made = finding.write_doubts(
        context.company_id, enquiry_id, [*by_code, *by_editor], actor=_actor(context)
    )
    return {"doubts_written": len(made), "doubts": [each.key for each in made]}


def _stopped(context: TaskContext, settings: Any, why: str) -> None:
    """The editor could not read: the doubts that code can find are written all the same."""
    enquiry_id = _enquiry_id(context)
    material = finding.material_of(context.company_id, enquiry_id)
    finding.write_doubts(
        context.company_id, enquiry_id, finding.find_code_doubts(material), actor=_actor(context)
    )


RECEIVER = Receiver(DOUBTS, _gather, _keep, _stopped)
