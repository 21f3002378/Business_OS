"""Who speaks when, from the loudness of the sound files (S42). Settings: ``speakers.json``."""

from __future__ import annotations

import json
import re
import subprocess
from bisect import bisect_left, bisect_right
from functools import cache
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.core.errors import AppError
from app.engine.catalog.paths import catalog_file
from app.engine.tools.media import ffmpeg


class SyncSettings(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    window_seconds: float = Field(gt=0)
    search_seconds: float = Field(gt=0)
    trust_ratio: float = Field(gt=1)
    drift_at_most: float = Field(gt=0)


class LevellingSettings(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    voice_lufs: float = Field(le=0)
    gain_at_most_db: float = Field(gt=0)


class SpeakerSettings(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    frame_seconds: float = Field(gt=0, le=0.1)
    floor_percentile: float = Field(ge=0, le=50)
    speech_percentile: float = Field(ge=50, le=100)
    active_above_floor_db: float = Field(gt=0)
    quietest_speech_db: float = Field(le=0)
    lead_db: float = Field(gt=0)
    smooth_seconds: float = Field(ge=0)
    shortest_turn: float = Field(gt=0)
    join_gap: float = Field(ge=0)
    word_needs_share: float = Field(gt=0, le=1)
    no_own_speech_db: float = Field(gt=0)
    sync: SyncSettings
    levelling: LevellingSettings


@cache
def speaker_settings() -> SpeakerSettings:
    text = catalog_file("video", "speakers.json").read_text(encoding="utf-8")
    return SpeakerSettings.model_validate(json.loads(text))


def expected_speaker(start: float, end: float, lines: list[dict]) -> str | None:
    """Who the made-up talk says spoke most of ``start``..``end`` (by the time that overlaps)."""
    share: dict[str, float] = {}
    for line in lines:
        covered = min(end, line["end"]) - max(start, line["start"])
        if covered > 0:
            share[line["name"]] = share.get(line["name"], 0.0) + covered
    return max(share, key=lambda name: share[name]) if share else None


def score_speakers(phrases: list, lines: list[dict]) -> tuple[int, int]:
    """(right, counted): a phrase counts when the made-up talk has speech in its time."""
    right = counted = 0
    for each in phrases:
        want = expected_speaker(each.start, each.end, lines)
        if want is None:
            continue
        counted += 1
        right += int(each.speaker == want)
    return right, counted


# --- the loudness curve of a file -------------------------------------------------------------

ANALYSIS_RATE = 16000
_TRUST_CAP = 99.0
_NEAR_PEAK_SECONDS = 0.5


def envelope(path: Path, frame_seconds: float, cache_to: Path | None = None) -> Any:
    """One loudness value (dBFS, RMS) for each ``frame_seconds`` of the sound of a file."""
    import numpy as np

    if cache_to is not None and cache_to.exists():
        return np.load(cache_to)
    size = max(1, round(ANALYSIS_RATE * frame_seconds))
    command = [
        ffmpeg.ffmpeg_path(), "-hide_banner", "-nostdin", "-v", "error", "-i", str(path),
        "-vn", "-ac", "1", "-ar", str(ANALYSIS_RATE), "-f", "s16le", "-",
    ]  # fmt: skip
    done = subprocess.run(command, capture_output=True, check=False)
    if done.returncode != 0:
        raise AppError(
            "The sound of this file could not be read.", code="ffmpeg_failed", status=422
        )
    samples = np.frombuffer(done.stdout, dtype="<i2").astype(np.float64) / 32768.0
    frames = len(samples) // size
    blocks = samples[: frames * size].reshape(frames, size)
    levels = 20 * np.log10(np.sqrt((blocks**2).mean(axis=1)) + 1e-9)
    if cache_to is not None:
        cache_to.parent.mkdir(parents=True, exist_ok=True)
        np.save(cache_to, levels)
    return levels


def floor_and_speech(levels: Any, settings: SpeakerSettings) -> tuple[float, float]:
    """The quiet room of a file and its speech level (two percentiles of its curve)."""
    import numpy as np

    if len(levels) == 0:
        return -90.0, -90.0
    floor, speech = np.percentile(levels, [settings.floor_percentile, settings.speech_percentile])
    return float(floor), float(speech)


def _shape(levels: Any, settings: SpeakerSettings) -> Any:
    """Clipped at the floor, the mean taken off, scaled to one; all zero when it is flat."""
    import numpy as np

    floor, _ = floor_and_speech(levels, settings)
    shaped = np.maximum(levels, floor) - floor
    shaped = shaped - shaped.mean()
    norm = float(np.sqrt((shaped**2).sum()))
    return shaped / norm if norm > 1e-9 else np.zeros_like(shaped)


def _best_lag(ref: Any, other: Any, frame: float, settings: SpeakerSettings) -> tuple[float, float]:
    """(lag in seconds, trust): ``ref[i + lag] ~ other[i]``, within the search window."""
    import numpy as np

    if len(ref) < 4 or len(other) < 4 or not ref.any() or not other.any():
        return 0.0, 0.0
    size = 1 << (len(ref) + len(other) - 1).bit_length()
    spectrum = np.fft.rfft(ref, size) * np.conj(np.fft.rfft(other, size))
    full = np.fft.irfft(spectrum, size)
    reach = int(settings.sync.search_seconds / frame)
    lags = np.arange(-reach, reach + 1)
    values = np.array([full[lag % size] for lag in lags])
    best = int(values.argmax())
    near = int(_NEAR_PEAK_SECONDS / frame)
    far = np.abs(lags - lags[best]) > near
    second = float(values[far].max()) if far.any() else 0.0
    trust = _TRUST_CAP if second <= 1e-9 else min(_TRUST_CAP, float(values[best]) / second)
    shift = float(lags[best])
    if 0 < best < len(values) - 1:  # a parabola through the peak and its two neighbours
        left, mid, right = values[best - 1], values[best], values[best + 1]
        bend = left - 2 * mid + right
        if abs(bend) > 1e-12:
            shift += 0.5 * (left - right) / bend
    return shift * frame, trust if values[best] > 0 else 0.0


def starts_at(reference: Any, other: Any, settings: SpeakerSettings) -> dict[str, Any]:
    """When the second 0 of ``other`` happened on the clock of ``reference``, and how sure we are.

    Two windows are compared, at the start and at the end; a camera that runs a little too fast or
    too slow shows as drift between the two.
    """
    frame = settings.frame_seconds
    window = int(settings.sync.window_seconds / frame)
    start_lag, start_trust = _best_lag(
        _shape(reference[:window], settings), _shape(other[:window], settings), frame, settings
    )
    end_lag, end_trust = _best_lag(
        _shape(reference[-window:], settings), _shape(other[-window:], settings), frame, settings
    )
    # The end windows begin at different places of their files
    end_start = end_lag + (len(reference) - min(window, len(reference))) * frame
    end_start -= (len(other) - min(window, len(other))) * frame
    drift = abs(end_start - start_lag)
    trust = min(start_trust, end_trust)
    in_step = trust >= settings.sync.trust_ratio and drift <= settings.sync.drift_at_most
    return {
        "starts_at": round(float(start_lag), 3),
        "trust": round(float(trust), 2),
        "drift": round(float(drift), 3),
        "in_step": bool(in_step),
    }


# --- levelling and the mix --------------------------------------------------------------------

_INTEGRATED = re.compile(r"^\s*I:\s*(-?[\d.]+)\s*LUFS", re.MULTILINE)


def loudness_of(path: Path) -> float | None:
    """The gated loudness of a file in LUFS (silence does not count), or None when it has none."""
    done = ffmpeg.run_ffmpeg(["-i", str(path), "-vn", "-af", "ebur128", "-f", "null", "-"])
    found = _INTEGRATED.findall(done.stderr)
    return float(found[-1]) if found else None


def gains_for(loudness: list[float | None], settings: SpeakerSettings) -> list[float]:
    """Each track's gain in dB to reach ``voice_lufs``; never more than ``gain_at_most_db``."""
    most = settings.levelling.gain_at_most_db
    return [
        0.0
        if each is None
        else round(max(-most, min(most, settings.levelling.voice_lufs - each)), 2)
        for each in loudness
    ]


def mix_tracks(tracks: list[Path], target: Path, settings: SpeakerSettings) -> list[float]:
    """One file from each person's track, each brought to one level first. Returns the gains."""
    gains = gains_for([loudness_of(each) for each in tracks], settings)
    inputs: list[str] = []
    parts = []
    for number, (each, gain) in enumerate(zip(tracks, gains, strict=True)):
        inputs += ["-i", str(each)]
        parts.append(f"[{number}:a]aresample=48000,pan=mono|c0=c0,volume={gain}dB[t{number}]")
    joined = "".join(f"[t{number}]" for number in range(len(tracks)))
    graph = ";".join(parts) + f";{joined}amix=inputs={len(tracks)}:normalize=0:duration=longest[o]"
    ffmpeg.run_ffmpeg(
        [*inputs, "-filter_complex", graph, "-map", "[o]", "-c:a", "flac", str(target)]
    )
    return gains


# --- who speaks when --------------------------------------------------------------------------

_NEAREST_TURN_SECONDS = 0.5  # a word between turns goes to a turn this near (S42-04)
_SILENT_DB = -120.0


def track_keys(count: int) -> list[str]:
    """The speaker keys of the tracks, in their order: T1, T2, ... (names come from a map)."""
    return [f"T{number}" for number in range(1, count + 1)]


def _frames(seconds: float, frame: float) -> int:
    """A window of ``seconds`` as an odd number of frames (at least one)."""
    return max(1, round(seconds / frame)) | 1


def _moving_median(values: Any, size: int) -> Any:
    import numpy as np

    values = np.asarray(values, dtype=np.float64)
    if size <= 1 or len(values) == 0:
        return values.copy()
    half = size // 2
    windows = np.lib.stride_tricks.sliding_window_view(np.pad(values, half, mode="edge"), size)
    out = np.empty(len(values))
    step = 50_000  # in parts, so an hour of sound does not need a large block of memory
    for at in range(0, len(values), step):
        out[at : at + step] = np.median(windows[at : at + step], axis=1)
    return out


def _on_one_clock(curves: list[Any], starts: list[float], frame: float, fill: float) -> Any:
    """One row per curve on the main file's clock: a curve that started later is moved right."""
    import numpy as np

    shifts = [round(each / frame) for each in starts]
    length = max([0, *(shift + len(curve) for shift, curve in zip(shifts, curves, strict=True))])
    rows = np.full((len(curves), length), fill, dtype=np.float64)
    for number, (shift, curve) in enumerate(zip(shifts, curves, strict=True)):
        part = curve[-shift:] if shift < 0 else curve
        at = max(shift, 0)
        rows[number, at : at + len(part)] = part
    return rows


def _runs(labels: Any) -> list[tuple[int, int, int]]:
    """(label, first frame, frame after the last) for each run of one label."""
    import numpy as np

    if len(labels) == 0:
        return []
    edges = np.flatnonzero(np.diff(labels)) + 1
    starts = [0, *edges.tolist()]
    ends = [*edges.tolist(), len(labels)]
    return [(int(labels[start]), start, end) for start, end in zip(starts, ends, strict=True)]


def _join(turns: list[dict], gap: float) -> list[dict]:
    """Turns of one person with less than ``gap`` seconds between them become one."""
    out: list[dict] = []
    for turn in turns:
        last = out[-1] if out else None
        if last and last["speaker"] == turn["speaker"] and turn["start"] - last["end"] < gap:
            last["end"] = max(last["end"], turn["end"])
        else:
            out.append(dict(turn))
    return out


def _tidy(turns: list[dict], settings: SpeakerSettings) -> list[dict]:
    """Joined turns; a turn shorter than ``shortest_turn`` between two turns of another person
    is a back-channel ("hm", "yes"): it becomes part of that person's turn (the sound of it
    stays in the speaker's own spans, so it shows as ``with``)."""
    turns = _join(turns, settings.join_gap)
    changed = True
    while changed:
        changed = False
        for number in range(1, len(turns) - 1):
            before, turn, after = turns[number - 1], turns[number], turns[number + 1]
            short = turn["end"] - turn["start"] < settings.shortest_turn
            if short and before["speaker"] == after["speaker"] != turn["speaker"]:
                turn["speaker"] = before["speaker"]
                changed = True
        turns = _join(turns, settings.join_gap)
    for turn, after in zip(turns, turns[1:], strict=False):
        # Words of two people may overlap: the one who comes in takes the time from there
        if turn["start"] < after["start"] < turn["end"]:
            turn["end"] = after["start"]
    return turns


def _pieces(turns: list[dict], spoken: dict[str, list[list[float]]]) -> list[dict]:
    """Each turn cut where somebody else starts or stops speaking during it; ``with`` names
    the others who speak in that piece."""
    out: list[dict] = []
    for turn in turns:
        start, end, speaker = turn["start"], turn["end"], turn["speaker"]
        cuts = {start, end}
        for key, spans in spoken.items():
            if key != speaker:
                cuts.update(edge for span in spans for edge in span if start < edge < end)
        edges = sorted(cuts)
        for left, right in zip(edges, edges[1:], strict=False):
            middle = (left + right) / 2
            others = [
                key
                for key, spans in spoken.items()
                if key != speaker and any(a <= middle < b for a, b in spans)
            ]
            last = out[-1] if out else None
            if (
                last
                and last["speaker"] == speaker
                and last["with"] == others
                and last["end"] == left
            ):
                last["end"] = right
            else:
                out.append({"start": left, "end": right, "speaker": speaker, "with": others})
    return [
        {**each, "start": round(each["start"], 3), "end": round(each["end"], 3)}
        for each in out
        if each["end"] - each["start"] > 1e-6
    ]


def _summary(turns: list[dict], spoken: dict[str, list[list[float]]]) -> dict[str, Any]:
    seconds = {key: sum(b - a for a, b in spans) for key, spans in spoken.items()}
    total = sum(seconds.values())
    overlap = sum(each["end"] - each["start"] for each in turns if each["with"])
    return {
        "turns": turns,
        "keys": list(spoken),
        "shares": {
            key: round(value / total, 3) if total else 0.0 for key, value in seconds.items()
        },
        "overlap_seconds": round(overlap, 2),
        "spoken": {
            key: [[round(a, 3), round(b, 3)] for a, b in spans] for key, spans in spoken.items()
        },
    }


def find_turns(
    curves: list[Any],
    settings: SpeakerSettings,
    starts: list[float] | None = None,
    names: list[str] | None = None,
) -> dict[str, Any]:
    """Who speaks when, from one loudness curve (``envelope``) for each person's track.

    ``starts`` is each track's ``starts_at`` on the main file's clock (applied first), ``names``
    only make the sentence of a track that is left out. The answer: ``turns`` (``start``, ``end``,
    ``speaker``, ``with``), ``keys``, ``shares`` of speech, ``overlap_seconds``, ``left_out`` and
    ``spoken`` (the times each speaker's own voice is heard, for ``label_words``).
    """
    import numpy as np

    frame = settings.frame_seconds
    keys = track_keys(len(curves))
    names = names or keys
    starts = starts or [0.0] * len(curves)
    curves = [np.asarray(each, dtype=np.float64) for each in curves]
    marks = [floor_and_speech(each, settings) for each in curves]
    loudest = max((speech for _, speech in marks), default=_SILENT_DB)
    left_out = [
        {"key": key, "name": name, "says": f"{name} has almost no speech of its own"}
        for key, name, (_, speech) in zip(keys, names, marks, strict=True)
        if speech < loudest - settings.no_own_speech_db
    ]
    out_keys = {each["key"] for each in left_out}
    window = _frames(settings.smooth_seconds, frame)
    smooth = [_moving_median(each, window) for each in curves]
    # Each file against its own speech level, so a quiet microphone counts as much as a loud one
    level = _on_one_clock(
        [each - speech for each, (_, speech) in zip(smooth, marks, strict=True)],
        starts,
        frame,
        _SILENT_DB,
    )
    needs = [
        max(floor + settings.active_above_floor_db, settings.quietest_speech_db)
        for floor, _ in marks
    ]
    active = _on_one_clock(
        [(each >= need).astype(np.float64) for each, need in zip(smooth, needs, strict=True)],
        starts,
        frame,
        0.0,
    ).astype(bool)
    for number, key in enumerate(keys):
        if key in out_keys:
            active[number] = False
    # The race at each frame: the loudest active file speaks; others within lead_db speak too
    race = np.where(active, level, -np.inf)
    top = race.max(axis=0) if len(race) else np.zeros(0)
    main = race.argmax(axis=0) if len(race) else np.zeros(0, dtype=int)
    main = np.where(np.isfinite(top), main, -1)
    taking_part = active & (race >= top - settings.lead_db)
    # A moving median of the labels (for a yes-or-no label it is the larger part of the window)
    main = _smooth_labels(main, len(keys), window)
    spoken: dict[str, list[list[float]]] = {}
    for number, key in enumerate(keys):
        if key in out_keys:
            continue
        own = _moving_median(taking_part[number].astype(np.float64), window) > 0.5
        spoken[key] = [
            [start * frame, end * frame] for label, start, end in _runs(own.astype(int)) if label
        ]
    turns = [
        {"start": start * frame, "end": end * frame, "speaker": keys[label], "with": []}
        for label, start, end in _runs(main)
        if label >= 0
    ]
    found = _summary(_pieces(_tidy(turns, settings), spoken), spoken)
    found["left_out"] = left_out
    return found


def _smooth_labels(labels: Any, count: int, window: int) -> Any:
    """The label that holds most of the window around each frame (-1 is silence)."""
    import numpy as np

    if window <= 1 or len(labels) == 0:
        return labels
    kernel = np.ones(window)
    votes = np.stack(
        [
            np.convolve((labels == label).astype(np.float64), kernel, "same")
            for label in range(-1, count)
        ]
    )
    best = votes.argmax(axis=0) - 1
    # Keep the frame's own label when it ties with the winner
    own = votes[labels + 1, np.arange(len(labels))]
    return np.where(own >= votes.max(axis=0), labels, best)


def label_words(
    words: list[dict],
    turns: list[dict],
    settings: SpeakerSettings,
    spoken: dict[str, list[list[float]]] | None = None,
) -> list[dict]:
    """The words with a ``speaker`` key, and ``overlap: true`` inside an overlap.

    A word takes the speaker heard in at least ``word_needs_share`` of its time (``spoken``;
    without it, the turns and their ``with``), else the turn it touches most, else the nearest
    turn within half a second, else none. New dicts: the words given are not changed.
    """
    if spoken is None:
        spoken = {}
        for turn in turns:
            for key in [turn["speaker"], *turn["with"]]:
                spoken.setdefault(key, []).append([turn["start"], turn["end"]])
    heard_index = {key: _Spans(_merged(spans)) for key, spans in spoken.items()}
    turn_index = _Spans(sorted(turns, key=lambda turn: turn["start"]))
    out = []
    for word in words:
        start, end = float(word["start"]), float(word["end"])
        if end - start < settings.frame_seconds:  # a word with no length: its middle
            middle = (start + end) / 2
            start, end = middle - settings.frame_seconds / 2, middle + settings.frame_seconds / 2
        length = end - start
        heard = {key: index.covered(start, end) / length for key, index in heard_index.items()}
        touched = [
            (min(end, turn["end"]) - max(start, turn["start"]), turn)
            for turn in turn_index.near(start, end)
        ]
        touched = [(seconds, turn) for seconds, turn in touched if seconds > 0]
        most = max(touched, key=lambda each: each[0])[1] if touched else None
        able = [key for key, share in heard.items() if share >= settings.word_needs_share]
        if able:
            best = max(heard[key] for key in able)
            first = [key for key in able if heard[key] >= best - 1e-9]
            speaker = most["speaker"] if most and most["speaker"] in first else first[0]
        elif most:
            speaker = most["speaker"]
        else:
            speaker = _nearest(start, end, turn_index)
        together = sum(seconds for seconds, turn in touched if turn["with"])
        labelled = {**word, "speaker": speaker}
        if together / length >= settings.word_needs_share or len(able) > 1:
            labelled["overlap"] = True
        out.append(labelled)
    return out


def _merged(spans: list[list[float]]) -> list[list[float]]:
    out: list[list[float]] = []
    for a, b in sorted(spans):
        if out and a <= out[-1][1]:
            out[-1][1] = max(out[-1][1], b)
        else:
            out.append([a, b])
    return out


class _Spans:
    """Spans or turns sorted by their start, to find the ones near a time quickly."""

    def __init__(self, items: list) -> None:
        self.items = items
        self.starts = [self._edges(each)[0] for each in items]
        self.reach: list[float] = []  # the latest end so far: it only grows
        for each in items:
            self.reach.append(max(self.reach[-1] if self.reach else -1e18, self._edges(each)[1]))

    @staticmethod
    def _edges(item: Any) -> tuple[float, float]:
        if isinstance(item, dict):
            return item["start"], item["end"]
        return item[0], item[1]

    def near(self, start: float, end: float) -> list:
        """The items that may touch ``start``..``end``."""
        return self.items[bisect_right(self.reach, start) : bisect_left(self.starts, end)]

    def covered(self, start: float, end: float) -> float:
        return sum(
            max(0.0, min(end, b) - max(start, a))
            for a, b in (self._edges(each) for each in self.near(start, end))
        )


def _nearest(start: float, end: float, turns: _Spans) -> str | None:
    best, speaker = _NEAREST_TURN_SECONDS, None
    reach = _NEAREST_TURN_SECONDS
    for turn in turns.near(start - reach, end + reach):
        distance = max(turn["start"] - end, start - turn["end"], 0.0)
        if distance <= best:
            best, speaker = distance, turn["speaker"]
    return speaker


def from_engine_words(words: list[dict], settings: SpeakerSettings) -> dict[str, Any]:
    """Turns and shares in the shape of ``find_turns``, when the words already carry speaker
    ids (an engine that tells speakers apart, e.g. ``speaker_0``). Words without one are skipped."""
    known = sorted(
        (each for each in words if each.get("speaker")), key=lambda each: float(each["start"])
    )
    spoken: dict[str, list[list[float]]] = {}
    turns: list[dict] = []
    for word in known:
        start, end, key = float(word["start"]), float(word["end"]), word["speaker"]
        spans = spoken.setdefault(key, [])
        if spans and start - spans[-1][1] < settings.join_gap:
            spans[-1][1] = max(spans[-1][1], end)
        else:
            spans.append([start, end])
        last = turns[-1] if turns else None
        if last and last["speaker"] == key and start - last["end"] < settings.join_gap:
            last["end"] = max(last["end"], end)
        else:
            turns.append({"start": start, "end": end, "speaker": key, "with": []})
    found = _summary(_pieces(_tidy(turns, settings), spoken), spoken)
    found["left_out"] = []
    return found
