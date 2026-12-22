"""Finding the doubts of a video order (S38-06).

Code finds what can be measured: lengths, shapes, loudness, repeated sentences, private details.
The model, through ``ab.choose``, finds only what needs reading (an off-topic part, a name that
sounds wrong). In both cases code writes the question and the choices from ``doubts.json``."""

from __future__ import annotations

import re
import uuid
from dataclasses import dataclass, field
from typing import Any

from app.core.history import Actor, audit, emit_event
from app.core.transaction import transaction
from app.engine.tools.media import store, transcribe
from app.engine.tools.media.phrases import ROLE_ORDER, Phrase, phrase_list
from app.extensions import db
from app.models.media import MediaFile
from app.packs.client_work.orders import order_of
from app.packs.video.doubts import get_doubt, length_range, write_question
from app.packs.video.models import VideoDoubt

QUIET_LUFS = -30.0
SAME_WORDS_RATIO = 0.9
# One unsure phrase of a word or two is noise (a cough, "okay"); only a real sentence is asked
UNSURE_MIN_WORDS = 4
SPEAKING = ("main", "extra", "voice", "unknown")
LONGEST_WORDS = 160


@dataclass
class Material:
    """What the doubts are found from: the brief, the files and the phrases of the order."""

    details: dict[str, Any]
    files: list[MediaFile]
    phrases: list[Phrase] = field(default_factory=list)
    # file id -> its phrases
    by_file: dict[str, list[Phrase]] = field(default_factory=dict)

    def value(self, key: str) -> Any:
        return (self.details.get(key) or {}).get("value")


@dataclass(frozen=True)
class Found:
    key: str
    about: tuple[str, ...] = ()
    slots: tuple[tuple[str, str], ...] = ()
    source: str = "code"


def clock(seconds: float) -> str:
    minutes, rest = divmod(int(seconds), 60)
    return f"{minutes:02d}:{rest:02d}"


def long_clock(seconds: float) -> str:
    minutes, rest = divmod(int(round(seconds)), 60)
    return f"{minutes} min {rest} s" if minutes else f"{rest} s"


def material_of(company_id: uuid.UUID, enquiry_id: uuid.UUID) -> Material:
    order = order_of(company_id, enquiry_id)
    files = store.files_of(company_id, "order", enquiry_id)
    material = Material(details=dict(order.details) if order else {}, files=files)
    ranked = sorted(
        files,
        key=lambda each: (
            ROLE_ORDER.index(each.role),
            each.created_at,
        ),
    )
    for each in ranked:
        transcript = transcribe.latest(company_id, each)
        found = phrase_list(transcript) if transcript and transcript.phrases else []
        if found:
            material.by_file[str(each.id)] = found
            material.phrases += found
    return material


def where(ids: list[str] | tuple[str, ...], phrases: list[Phrase]) -> str:
    """The moments of the phrases, one for each group that runs on: "00:28 and 01:29"."""
    by_id = {each.id: each for each in phrases}
    moments: list[str] = []
    last: int | None = None
    for each in ids:
        phrase = by_id.get(each)
        number = int(each[1:]) if each[1:].isdigit() else None
        if phrase is not None and not (last is not None and number == last + 1):
            moments.append(clock(phrase.start))
        last = number
    return " and ".join(moments)


def words_of(ids: list[str] | tuple[str, ...], phrases: list[Phrase]) -> str:
    """What was said, copied from the phrases. Private text is never copied out."""
    by_id = {each.id: each for each in phrases}
    parts = [
        "(private)" if by_id[each].marks.get("private") else by_id[each].text
        for each in ids
        if each in by_id
    ]
    text = " ".join(parts)
    return text if len(text) <= LONGEST_WORDS else text[: LONGEST_WORDS - 1].rstrip() + "…"


def _video_files(material: Material) -> list[MediaFile]:
    return [each for each in material.files if each.kind == "video"]


def main_file(files: list[MediaFile]) -> MediaFile | None:
    """The main talk: the file with the role, else the longest video. None when there is none."""
    marked = [each for each in files if each.role == "main"]
    if marked:
        return marked[0]
    videos = [each for each in files if each.kind == "video"]
    return max(videos, key=lambda each: each.duration or 0, default=None)


def _two_takes(material: Material) -> list[Found]:
    """A repeated take: the phrases that say the same as earlier ones, run after run."""
    by_id = {each.id: each for each in material.phrases}
    found: list[Found] = []
    run: list[Phrase] = []

    def close() -> None:
        if not run:
            return
        later = [each.id for each in run]
        earlier = [each.marks["repeat_of"] for each in run]
        found.append(
            Found(
                "two_takes",
                (*earlier, *later),
                (
                    (
                        "where",
                        f"{where(earlier, material.phrases)} and {where(later, material.phrases)}",
                    ),
                    ("words", words_of(later, material.phrases)),
                ),
            )
        )
        run.clear()

    for phrase in material.phrases:
        earlier_id = phrase.marks.get("repeat_of")
        if earlier_id and earlier_id in by_id:
            if run and int(run[-1].marks["repeat_of"][1:]) + 1 != int(earlier_id[1:]):
                close()
            run.append(phrase)
        else:
            close()
    close()
    return found


def _private(material: Material) -> list[Found]:
    return [
        Found(
            "private",
            (each.id,),
            (
                ("where", where([each.id], material.phrases)),
                ("kinds", ", ".join(each.marks["private"])),
            ),
        )
        for each in material.phrases
        if each.marks.get("private")
    ]


def _unsure(material: Material) -> list[Found]:
    long = [
        each
        for each in material.phrases
        if each.marks.get("unsure")
        and not each.marks.get("private")
        and len(each.text.split()) >= UNSURE_MIN_WORDS
    ]
    if not long:
        return []
    ids = [each.id for each in long]
    return [Found("unsure_words", tuple(ids), (("where", where(ids, material.phrases)),))]


def _same_words(material: Material) -> list[Found]:
    found: list[Found] = []
    speaking = [each for each in material.files if str(each.id) in material.by_file]
    for number, first in enumerate(speaking):
        for second in speaking[number + 1 :]:
            one = {
                re.sub(r"\W+", " ", p.text.casefold()).strip()
                for p in material.by_file[str(first.id)]
            }
            two = {
                re.sub(r"\W+", " ", p.text.casefold()).strip()
                for p in material.by_file[str(second.id)]
            }
            one.discard("")
            two.discard("")
            smaller = min(len(one), len(two))
            if smaller and len(one & two) / smaller >= SAME_WORDS_RATIO:
                names = f"{first.name} and {second.name}"
                found.append(Found("same_words", (), (("files", names),)))
    return found


def _mixed(material: Material) -> list[Found]:
    wanted = material.value("captions") in ("simple", "big_word_by_word")
    if not wanted or material.value("captions_language"):
        return []
    text = " ".join(each.text for each in material.phrases)
    devanagari = len(re.findall(r"[\u0900-\u097F]", text))
    latin = len(re.findall(r"[A-Za-z]", text))
    letters = devanagari + latin
    if letters and min(devanagari, latin) / letters >= 0.2:
        return [Found("language_mix")]
    return []


def _why_not_in_step(each: MediaFile) -> str:
    if each.attributes.get("reason") == "no_sound":
        return "it has no sound to compare"
    return "its sound does not run together with it"


def _talk_doubts(material: Material) -> list[Found]:
    """The doubts of a talk of several people: how many files, which are not in step (S42-05)."""
    from app.packs.video.brief import kind_of
    from app.packs.video.kinds import get_kind

    kind = get_kind(kind_of(material.details))
    if kind is None or kind.talk is None:
        return []
    from app.packs.video.talks import people_count

    people = people_count(kind.talk, material.details)
    tracks = [each for each in material.files if each.role == "track"]
    found: list[Found] = []
    spoken = any(each.speaker for each in material.phrases)
    if people >= 2 and len(tracks) < 2 and not spoken:
        found.append(Found("one_file_many_voices", (), (("people", str(people)),)))
    if tracks and people >= 1 and len(tracks) != people:
        found.append(
            Found("tracks_count", (), (("people", str(people)), ("tracks", str(len(tracks)))))
        )
    for each in material.files:
        if each.role not in ("track", "camera") or each.attributes.get("left_out"):
            continue
        if each.attributes.get("in_step") is False:
            slots = (("file", each.name), ("reason", _why_not_in_step(each)))
            found.append(Found("not_in_step", (str(each.id),), slots))
        if each.attributes.get("no_own_speech"):
            found.append(Found("no_own_speech", (str(each.id),), (("file", each.name),)))
    return found


def find_code_doubts(material: Material) -> list[Found]:
    found: list[Found] = []
    main = main_file(material.files)
    videos = _video_files(material)
    if videos and not any(each.role == "main" for each in material.files):
        found.append(Found("no_main"))
    wanted = length_range(material.value("length"))
    if main is not None and wanted and (main.duration or 0) and (main.duration or 0) < wanted[0]:
        label = str(material.value("length")).replace("_", " ")
        found.append(
            Found("too_short", (), (("have", long_clock(main.duration or 0)), ("want", label)))
        )
    music = [each for each in material.files if each.role == "music" and each.duration]
    if music and main is not None and main.duration and music[0].duration < main.duration * 0.98:
        found.append(
            Found(
                "music_short",
                (),
                (
                    ("music", long_clock(music[0].duration or 0)),
                    ("video", long_clock(main.duration)),
                ),
            )
        )
    shapes = {
        "upright" if (each.probe.get("height") or 0) > (each.probe.get("width") or 0) else "wide"
        for each in videos
        if each.probe.get("width")
    }
    if len(shapes) > 1:
        found.append(Found("shapes", (), (("shapes", " and ".join(sorted(shapes))),)))
    loudness = (main.probe or {}).get("integrated_lufs") if main else None
    if loudness is not None and loudness < QUIET_LUFS:
        found.append(Found("quiet", (), (("lufs", f"{loudness:.0f} LUFS"),)))
    found += _same_words(material) + _two_takes(material) + _private(material)
    found += _unsure(material) + _mixed(material)
    found += _talk_doubts(material)
    return found


def found_from_picks(material: Material, picks: list[dict[str, Any]]) -> list[Found]:
    """What the model chose, as doubts; the question comes from data. Private text is never
    shown in a question; a pick of a kind that code finds as well is dropped when it repeats."""
    found = []
    for pick in picks:
        ids = tuple(pick["about"])
        slots = (
            ("where", where(ids, material.phrases)),
            ("words", words_of(ids, material.phrases)),
            ("kinds", "something private"),
        )
        found.append(Found(pick["choice"], ids, slots, source="editor"))
    return found


def write_doubts(
    company_id: uuid.UUID,
    enquiry_id: uuid.UUID,
    found: list[Found],
    *,
    actor: Actor,
) -> list[VideoDoubt]:
    """Write down the doubts that are not written yet (same kind about the same things), then
    say that they are ready. Safe to repeat."""
    from sqlalchemy import select

    made: list[VideoDoubt] = []
    with transaction():
        have = {
            (each.key, tuple(each.about))
            for each in db.session.scalars(
                select(VideoDoubt).where(
                    VideoDoubt.company_id == company_id, VideoDoubt.enquiry_id == enquiry_id
                )
            )
        }
        taken = [(key, set(about)) for key, about in have]
        for each in found:
            kind = get_doubt(each.key)
            if kind is None or each.source not in kind.sources:
                continue
            if any(
                key == each.key and (set(each.about) & about or not each.about and not about)
                for key, about in taken
            ):
                continue
            taken.append((each.key, set(each.about)))
            row = VideoDoubt(
                company_id=company_id,
                enquiry_id=enquiry_id,
                key=each.key,
                source=each.source,
                about=list(each.about),
                question=write_question(kind, **dict(each.slots)),
                choices=[choice.model_dump() for choice in kind.choices],
                default=kind.default,
                state="found",
                data_origin="system",
            )
            db.session.add(row)
            made.append(row)
        db.session.flush()
        for row in made:
            audit(
                company_id,
                "video.doubt_found",
                actor=actor,
                target_type="video_doubt",
                target_id=row.id,
                details={"key": row.key, "source": row.source},
            )
        if made:
            emit_event(company_id, "video.doubts_ready", {"enquiry_id": str(enquiry_id)})
    return made
