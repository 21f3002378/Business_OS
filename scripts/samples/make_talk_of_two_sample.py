"""Make a talk of two people (about 5 minutes) for the media desk:
``python make_talk_of_two_sample.py OUTDIR``.

Windows only: two Windows voices (``System.Speech``, through PowerShell) say made-up lines from
``talk_of_two_sample.json``; ffmpeg makes the rest. Output, all in OUTDIR:

- ``track_a.wav``, ``track_b.wav``: the sound of each person (the other voice leaks in at -24 dB,
  and soft noise at -70 dBFS)
- ``mixed.wav``: both voices in one file
- ``cam_a.mp4``, ``cam_b.mp4``, ``cam_wide.mp4``: three cameras, 1920x1080, 25 fps, each with the
  mix as its own sound; ``cam_b`` starts 1.3 s after the sound, so it must be put in step
- ``expected.json``: every line (who, start, end, text), the planted overlap, back-channel and
  long pauses with times, and where each camera starts

Planted: one overlap, one back-channel inside a gap, two long pauses (3.0 s and 2.4 s), one long
turn of one person, and a spoken phone number. Nothing here is a real person or a real voice.
Give an OUTDIR outside the repository: the files are never committed.
"""

from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

from make_talking_sample import FONT, RATE, duration, run, speak

HERE = Path(__file__).parent
CAMERA_LATE = 1.3
BLEED_DB = -24
NOISE_DB = -70


def timeline(items: list[dict], lengths: list[float]) -> tuple[list[dict], float]:
    """Where each line starts: after the one before, with its gap; an overlap starts it earlier."""
    lines: list[dict] = []
    clock = 0.0
    for item, length in zip(items, lengths, strict=True):
        gap = -item["overlap"] if "overlap" in item else item.get("gap", 0.35)
        start = max(0.0, clock + gap)
        end = start + length
        lines.append(
            {
                "who": item["who"],
                "start": round(start, 2),
                "end": round(end, 2),
                "text": item["say"],
                **({"planted": item["planted"]} if "planted" in item else {}),
            }
        )
        clock = end + item.get("pause_after", 0.0)
        if "pause_after" in item:
            lines[-1]["pause_after"] = item["pause_after"]
    return lines, clock + 1.0


def person_track(lines: list[dict], clips: list[Path], who: str, total: float, target: Path):
    """The wav of one person: each of their lines at its time, silence between."""
    mine = [(line, clip) for line, clip in zip(lines, clips, strict=True) if line["who"] == who]
    inputs: list[str] = []
    for _, clip in mine:
        inputs += ["-i", str(clip)]
    delays = [
        f"[{n}:a]aresample={RATE},adelay={int(line['start'] * 1000)}:all=1[d{n}]"
        for n, (line, _) in enumerate(mine)
    ]
    joined = "".join(f"[d{n}]" for n in range(len(mine)))
    graph = ";".join(delays) + f";{joined}amix=inputs={len(mine)}:normalize=0:duration=longest,apad[o]"
    run([*inputs, "-filter_complex", graph, "-map", "[o]", "-t", f"{total:.2f}", "-ac", "1",
         "-ar", str(RATE), str(target)])  # fmt: skip


def with_bleed(own: Path, other: Path, total: float, target: Path) -> None:
    graph = (
        f"[1:a]volume={BLEED_DB}dB[b];"
        f"anoisesrc=r={RATE}:a=0.0003:c=white:d={total:.2f}[n];"
        "[0:a][b][n]amix=inputs=3:normalize=0:duration=first[o]"
    )
    run(["-i", str(own), "-i", str(other), "-filter_complex", graph, "-map", "[o]",
         "-ac", "1", "-ar", str(RATE), str(target)])  # fmt: skip


def camera(label: str, boxes: list[int], sound: Path, start: float, total: float, target: Path):
    picture = f"color=c=0x1f2937:s=1920x1080:r=25:d={total - start:.2f}"
    for x in boxes:
        picture += f",drawbox=x={x}:y=200:w=360:h=360:color=0x10b981@0.8:t=fill"
    picture += (
        f",drawtext=fontfile='{FONT}':text='{label}':fontcolor=white:fontsize=72:"
        "x=(w-text_w)/2:y=760"
    )
    run(["-f", "lavfi", "-i", picture, "-ss", f"{start:.2f}", "-i", str(sound),
         "-af", "volume=-6dB", "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
         "-c:a", "aac", "-shortest", str(target)])  # fmt: skip


def main(outdir: str) -> None:
    out = Path(outdir)
    out.mkdir(parents=True, exist_ok=True)
    data = json.loads((HERE / "talk_of_two_sample.json").read_text(encoding="utf-8"))
    items = data["items"]
    with tempfile.TemporaryDirectory() as temp:
        folder = Path(temp)
        clips: list[Path] = [Path()] * len(items)
        for who in ("A", "B"):
            where = [n for n, each in enumerate(items) if each["who"] == who]
            (folder / who).mkdir()
            made = speak([items[n]["say"] for n in where], data["voices"][who], folder / who)
            for n, clip in zip(where, made, strict=True):
                clips[n] = clip
        lengths = [duration(clip) for clip in clips]
        lines, total = timeline(items, lengths)
        clean = {who: folder / f"clean_{who}.wav" for who in ("A", "B")}
        for who in clean:
            person_track(lines, clips, who, total, clean[who])
        with_bleed(clean["A"], clean["B"], total, out / "track_a.wav")
        with_bleed(clean["B"], clean["A"], total, out / "track_b.wav")
        run(["-i", str(clean["A"]), "-i", str(clean["B"]), "-filter_complex",
             "amix=inputs=2:normalize=0:duration=longest", "-ac", "1", str(out / "mixed.wav")])  # fmt: skip
    mixed = out / "mixed.wav"
    names = data["names"]
    camera(names["A"], [400], mixed, 0.0, total, out / "cam_a.mp4")
    camera(names["B"], [1160], mixed, CAMERA_LATE, total, out / "cam_b.mp4")
    camera("Both", [400, 1160], mixed, 0.0, total, out / "cam_wide.mp4")
    pauses = [
        {"start": line["end"], "end": round(line["end"] + line["pause_after"], 2)}
        for line in lines
        if "pause_after" in line
    ]
    expected = {
        "duration": round(duration(mixed), 2),
        "names": names,
        "lines": [
            {**line, "name": names[line["who"]]} for line in lines
        ],
        "pauses": pauses,
        "cameras": {
            "cam_a": {"who": names["A"], "starts_at": 0.0},
            "cam_b": {"who": names["B"], "starts_at": CAMERA_LATE},
            "cam_wide": {"who": "wide", "starts_at": 0.0},
        },
    }
    (out / "expected.json").write_text(json.dumps(expected, indent=2), encoding="utf-8")
    print(f"talk of two: {expected['duration']:.0f} s, {len(lines)} lines, files in {out}")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("Usage: python make_talk_of_two_sample.py OUTDIR")
    main(sys.argv[1])
