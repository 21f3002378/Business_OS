"""Make a 3-minute talking sample for the media desk: ``python make_talking_sample.py OUTDIR``.

Windows only. The speech is made by Windows speech (``System.Speech``, through PowerShell) from
made-up words in ``talking_sample.json``; the picture and the sounds are made by ffmpeg. Output:

- ``talk.mp4``: 1080p, a calm picture with a shape and the text "Sample speaker", and the speech
- ``music.wav``: 60 seconds of soft chords, shorter than the talk on purpose
- ``expected.json``: where the planted problems are, with their times

Planted problems: a false start, a sentence said twice (the first time wrong), three long pauses,
"is it recording? okay", and a spoken phone number. Nothing here is real footage or a real voice.
Give an OUTDIR outside the repository, such as a scratchpad: the files are never committed.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).parent
FONT = "C\\:/Windows/Fonts/arial.ttf"
RATE = 22050


def ffmpeg_path() -> str:
    found = shutil.which("ffmpeg")
    if not found:
        raise SystemExit("ffmpeg is not installed (or not on the PATH).")
    return found


def run(args: list[str]) -> None:
    subprocess.run([ffmpeg_path(), "-hide_banner", "-loglevel", "error", "-y", *args], check=True)


def duration(path: Path) -> float:
    probe = shutil.which("ffprobe") or "ffprobe"
    done = subprocess.run(
        [probe, "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
        capture_output=True,
        text=True,
        check=True,
    )
    return float(done.stdout.strip())


def speak(lines: list[str], voice: str, folder: Path) -> list[Path]:
    """One wav for each line, all made by one run of PowerShell."""
    (folder / "lines.json").write_text(json.dumps(lines), encoding="utf-8")
    script = folder / "speak.ps1"
    script.write_text(
        "Add-Type -AssemblyName System.Speech\n"
        "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer\n"
        f"$s.SelectVoice('{voice}')\n"
        "$s.Rate = 0\n"
        f"$lines = Get-Content -Raw -Encoding UTF8 '{folder / 'lines.json'}' | ConvertFrom-Json\n"
        "for ($i = 0; $i -lt $lines.Count; $i++) {\n"
        f"  $s.SetOutputToWaveFile(('{folder}\\say{{0:D3}}.wav' -f $i))\n"
        "  $s.Speak($lines[$i])\n"
        "  $s.SetOutputToNull()\n"
        "}\n",
        encoding="utf-8",
    )
    subprocess.run(
        ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(script)], check=True
    )
    return [folder / f"say{index:03d}.wav" for index in range(len(lines))]


def make_sound(data: dict, folder: Path) -> tuple[Path, list[dict]]:
    items = data["items"]
    says = [each["say"] for each in items if "say" in each]
    spoken = iter(speak(says, data["voice"], folder))
    parts: list[Path] = []
    planted: list[dict] = []
    clock = 0.0
    for index, item in enumerate(items):
        piece = folder / f"part{index:03d}.wav"
        if "say" in item:
            run(["-i", str(next(spoken)), "-ac", "1", "-ar", str(RATE), str(piece)])
        else:
            run(["-f", "lavfi", "-i", f"anullsrc=r={RATE}:cl=mono", "-t", str(item["pause"]),
                 str(piece)])  # fmt: skip
        length = duration(piece)
        if item.get("planted"):
            planted.append(
                {
                    "problem": item["planted"],
                    "start": round(clock, 2),
                    "end": round(clock + length, 2),
                    "text": item.get("say"),
                }
            )
        clock += length
        parts.append(piece)
    listing = folder / "parts.txt"
    listing.write_text("".join(f"file '{part.as_posix()}'\n" for part in parts), encoding="utf-8")
    whole = folder / "talk.wav"
    run(["-f", "concat", "-safe", "0", "-i", str(listing), "-c", "copy", str(whole)])
    return whole, planted


def make_picture_and_talk(sound: Path, title: str, target: Path) -> None:
    seconds = duration(sound)
    picture = (
        f"color=c=0x1f2937:s=1920x1080:r=25:d={seconds:.2f},"
        "drawbox=x=760:y=260:w=400:h=400:color=0x10b981@0.8:t=fill,"
        f"drawtext=fontfile='{FONT}':text='Sample speaker':fontcolor=white:fontsize=72:"
        "x=(w-text_w)/2:y=760"
    )
    run(
        ["-f", "lavfi", "-i", picture, "-i", str(sound), "-c:v", "libx264", "-preset", "ultrafast",
         "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(target)]
    )  # fmt: skip


def make_music(target: Path) -> None:
    chords = "sin(2*PI*220*t)+sin(2*PI*277.18*t)+sin(2*PI*329.63*t)"
    run(
        ["-f", "lavfi", "-i", f"aevalsrc='0.12*({chords})':s=44100:d=60:c=stereo",
         "-af", "afade=t=in:st=0:d=3,afade=t=out:st=56:d=4", str(target)]
    )  # fmt: skip


def main(outdir: str) -> None:
    out = Path(outdir)
    out.mkdir(parents=True, exist_ok=True)
    data = json.loads((HERE / "talking_sample.json").read_text(encoding="utf-8"))
    with tempfile.TemporaryDirectory() as temp:
        sound, planted = make_sound(data, Path(temp))
        make_picture_and_talk(sound, data["title"], out / "talk.mp4")
    make_music(out / "music.wav")
    (out / "expected.json").write_text(
        json.dumps({"duration": round(duration(out / "talk.mp4"), 2), "planted": planted}, indent=2),
        encoding="utf-8",
    )
    print(f"talk.mp4 {duration(out / 'talk.mp4'):.0f} s, music.wav, expected.json in {out}")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("Usage: python make_talking_sample.py OUTDIR")
    main(sys.argv[1])
