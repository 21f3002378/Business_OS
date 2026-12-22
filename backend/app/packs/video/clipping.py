"""The moments of a long talk, for short clips (S41-03).

The clips editor picks moments (``ab.pick_moments``); code gathers what she reads, checks what
she gave, writes the plan card from a line in data and keeps the cut. The card is facts only: no
model writes it (D31). The owner presses Approve or Change (D81)."""

from __future__ import annotations

import json
import uuid
from functools import lru_cache
from typing import Any

from app.core.history import Actor, audit, emit_event
from app.core.transaction import transaction
from app.engine.catalog.paths import catalog_file
from app.extensions import db
from app.packs.video import cutting, finding, pasting, reviewing
from app.packs.video.doubts import length_range
from app.packs.video.kinds import ClipSettings, get_kind
from app.packs.video.models import VideoCut


@lru_cache(maxsize=1)
def words() -> dict[str, Any]:
    """The sentences of the card, from ``catalog/video/clips.json``."""
    return json.loads(catalog_file("video", "clips.json").read_text("utf-8"))


def settings_of_kind(key: str) -> ClipSettings | None:
    kind = get_kind(key)
    return kind.clips if kind else None


def clock(seconds: float) -> str:
    whole = int(round(seconds))
    return f"{whole // 60}:{whole % 60:02d}"


def count_asked(material: finding.Material, clips: ClipSettings) -> int:
    """How many clips the client asked for, from the brief; one when nothing is said. The
    ability caps it again by what the talk can hold."""
    said = str(material.value(clips.count_field) or "")
    if said.isdigit():  # a whole number is used as it is (the ability caps it)
        return max(1, int(said))
    return clips.counts.get(said, 1)


def seconds_wanted(material: finding.Material, clips: ClipSettings) -> tuple[float, float]:
    """The shortest and the longest clip: from the brief's length, never above ``most_seconds``."""
    least = float(words().get("least_seconds", 15))
    most = float(min(clips.most_seconds, words().get("most_seconds", clips.most_seconds)))
    found = length_range(material.value("length"))
    if found:
        least, most = max(least, float(found[0])), min(most, float(found[1]))
    return (least, most) if least < most else (float(words().get("least_seconds", 15)), most)


def wanted_spans(text: str, phrases: list[Any]) -> list[list[str]]:
    """The client's own moments, as spans of phrases. "1:10 to 1:40" is one span; one time alone
    is the phrase it falls in. Code reads the times (``pasting.read_time``); the rest is left."""
    spans: list[list[str]] = []
    for line in (each for each in text.replace(";", "\n").splitlines() if each.strip()):
        pieces = [each for each in line.replace(" - ", " to ").replace("–", " to ").split(" to ")]
        times = [pasting.read_time(each) for each in pieces]
        times = [each for each in times if each is not None]
        if not times:
            continue
        low, high = times[0], times[-1]
        inside = [each for each in phrases if each.end > low and each.start < max(high, low + 0.1)]
        if inside:
            spans.append([inside[0].id, inside[-1].id])
    return spans


def round_two(company_id: uuid.UUID, enquiry_id: uuid.UUID) -> tuple[list[dict[str, Any]], int]:
    """Round 2: the clips that stay as they were (put back by code, unchanged) and how many
    clips change. A clip stays unless the client's notes asked to change what it holds (cut
    this, keep more, another wish)."""
    from app.packs.video import reviewing

    last = cutting.latest_cut(company_id, enquiry_id)
    moments = (last.choice or {}).get("moments") if last else None
    asked = reviewing.rules_for_next_round(company_id, enquiry_id)
    if not moments or not asked.get("given"):
        return [], 0
    changed = set(asked.get("changed_sections") or [])
    kept = [dict(each) for number, each in enumerate(moments, 1) if number not in changed]
    return kept, len(moments) - len(kept)


def fixed_moments(company_id: uuid.UUID, enquiry_id: uuid.UUID) -> list[dict[str, Any]]:
    return round_two(company_id, enquiry_id)[0]


def given_for_moments(company_id: uuid.UUID, enquiry_id: uuid.UUID) -> dict[str, Any] | None:
    """What ``ab.pick_moments`` reads: the parts of the main talk and the brief."""
    material = finding.material_of(company_id, enquiry_id)
    clips = settings_of_kind(cutting.kind_key(company_id, enquiry_id))
    given = cutting.given_for(company_id, enquiry_id)
    if given is None or clips is None:
        return None
    main = finding.main_file(material.files)
    phrases = material.by_file.get(str(main.id), []) if main else []
    by_id = {each.id: each for each in phrases}
    for part in given["parts"]:
        part["pause_before"] = round(
            float(getattr(by_id.get(part["id"]), "pause_before", 0) or 0), 2
        )
    least, most = seconds_wanted(material, clips)
    own = material.value(clips.own_field)
    given.update(
        count=count_asked(material, clips),
        least_seconds=least,
        most_seconds=most,
        wanted=wanted_spans(str(own), phrases) if own else [],
        fixed=[],
    )
    kept, changed = round_two(company_id, enquiry_id)
    if kept:
        # Round 2: the good clips are taken already; Riya picks only the others
        given.update(fixed=[[each["first"], each["last"]] for each in kept], count=changed)
    return given


def card_text(choice: dict[str, Any], phrases: list[Any], *, asked: int) -> str:
    """The plan card, written by code from the lines in data."""
    by_id = {each.id: each for each in phrases}
    lines = [words()["card_total_line"].format(count=len(choice["moments"]))]
    for number, each in enumerate(choice["moments"], 1):
        lines.append(
            words()["card_line"].format(
                number=number,
                title=each["title"],
                start=clock(by_id[each["first"]].start),
                end=clock(by_id[each["last"]].end),
                seconds=round(each["seconds"]),
                hook=each["hook"],
            )
        )
    if len(choice["moments"]) < asked and choice.get("fewer_because"):
        why = words()["fewer_because"].get(choice["fewer_because"], choice["fewer_because"])
        lines.append(
            words()["fewer_line"].format(asked=asked, found=len(choice["moments"]), why=why)
        )
    return "\n".join(lines)


def keep_moments(
    company_id: uuid.UUID, enquiry_id: uuid.UUID, result: dict[str, Any], *, actor: Actor
) -> VideoCut:
    """A new cut of the next round, state ``planned``, with the card written by code. It keeps the
    shape the review and the delivery notes read: ``sections``, ``keep``, ``cut``, ``seconds``."""
    last = cutting.latest_cut(company_id, enquiry_id)
    material = finding.material_of(company_id, enquiry_id)
    clips = settings_of_kind(cutting.kind_key(company_id, enquiry_id))
    phrases = cutting.phrases_of_main(company_id, enquiry_id)
    headings = reviewing.rules_for_next_round(company_id, enquiry_id).get("headings", {})
    kept = fixed_moments(company_id, enquiry_id)
    order = [each.id for each in phrases]
    moments = sorted(
        [*kept, *result["moments"]],
        key=lambda each: order.index(each["first"]) if each["first"] in order else 0,
    )
    wanted = {key.casefold(): value for key, value in headings.items() if value}
    for each in moments:
        # A new heading of the client replaces the title, on the short and on its section
        each["title"] = wanted.get(str(each["title"]).casefold(), each["title"])
    choice = {
        "moments": moments,
        "sections": [
            {"title": each["title"], "first": each["first"], "last": each["last"]}
            for each in moments
        ],
        "keep": [one for each in moments for one in each["ids"]],
        "cut": {},
        "seconds": round(sum(each["seconds"] for each in moments), 1),
        "fewer_because": result.get("fewer_because", ""),
    }
    asked = count_asked(material, clips) if clips else len(moments)
    with transaction():
        cut = VideoCut(
            company_id=company_id,
            enquiry_id=enquiry_id,
            round=(last.round + 1) if last else 1,
            version=1,
            state="planned",
            choice=choice,
            plan={"text": card_text(choice, phrases, asked=asked), "asked": asked},
            data_origin="entered",
        )
        db.session.add(cut)
        db.session.flush()
        details = {"cut_id": str(cut.id), "round": cut.round, "moments": len(moments)}
        for event in (cutting.CHOSEN, cutting.PLAN_READY):
            audit(
                company_id,
                event,
                actor=actor,
                target_type="enquiry",
                target_id=enquiry_id,
                details=details,
            )
            emit_event(company_id, event, cutting.event_payload(company_id, enquiry_id, cut))
    return cut
