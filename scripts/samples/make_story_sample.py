"""Make the sample for a narrated video: ``python make_story_sample.py OUTDIR``.

Windows only (the consent sentence is read by the Windows voice "Microsoft Zira Desktop",
through PowerShell). Everything is made up: no real person, no real footage, no real voice.

- ``consent_en.wav``: the English consent sentence of the made-up speaker "Asha"
- ``p1.jpg`` to ``p8.jpg``: eight drawn pictures, 1920x1080
- ``c1.mp4`` to ``c3.mp4``: three short clips (6, 5 and 4 seconds), made from drawn pictures
- ``music.wav``: 70 seconds of soft chords
- ``story.txt``: a short telling with one number and one name

Give an OUTDIR outside the repository: the files are never committed. It needs the backend's
Python (OpenCV, numpy) and ffmpeg."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

import cv2

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
import make_shot_cases as scenes  # noqa: E402

SPEAKER, STUDIO, CLIENT = "Asha", "Frame Forward Studio", "Meera"
PICTURES = ("shop", "cup", "crowd", "rain", "book", "cake", "tree", "bicycle")
CLIPS = (("c1.mp4", "road", 6), ("c2.mp4", "sun_hills", 5), ("c3.mp4", "laptop", 4))
STORY = (
    "My tea corner opened in 2019 in a lane near the old market. The first customer was the man "
    "who sweeps the street. Asha pours the first cup for him every morning. Now the lane smells "
    "of ginger before the shops open, and the students come after school to read."
)


def ffmpeg(*args: str) -> None:
    exe = shutil.which("ffmpeg")
    if not exe:
        raise SystemExit("ffmpeg is not installed (or not on the PATH).")
    subprocess.run([exe, "-hide_banner", "-loglevel", "error", "-y", *args], check=True)


def big(name: str, path: Path) -> None:
    picture = scenes.SCENES[name]()
    cv2.imwrite(str(path), cv2.resize(picture, (1920, 1080), interpolation=cv2.INTER_CUBIC))


def consent(folder: Path) -> None:
    words = json.loads(
        (HERE.parents[1] / "backend/catalog/video/voice_consent.json").read_text("utf-8")
    )
    text = words["text"]["en"].format(speaker=SPEAKER, studio=STUDIO, client=CLIENT)
    script = folder / "say.ps1"
    script.write_text(
        "Add-Type -AssemblyName System.Speech\n"
        "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer\n"
        "$s.SelectVoice('Microsoft Zira Desktop')\n"
        f"$s.SetOutputToWaveFile('{folder / 'consent_en.wav'}')\n"
        f"$s.Speak('{text.replace(chr(39), '')}')\n"
        "$s.SetOutputToNull()\n",
        encoding="utf-8",
    )
    subprocess.run(
        ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(script)], check=True
    )
    script.unlink()


def main() -> None:
    if len(sys.argv) != 2:
        raise SystemExit("Usage: python make_story_sample.py OUTDIR")
    folder = Path(sys.argv[1])
    folder.mkdir(parents=True, exist_ok=True)
    for number, name in enumerate(PICTURES, 1):
        big(name, folder / f"p{number}.jpg")
    for target, name, seconds in CLIPS:
        still = folder / f"{Path(target).stem}.png"
        big(name, still)
        ffmpeg(
            "-loop", "1", "-framerate", "25", "-i", str(still), "-t", str(seconds),
            "-vf", "zoompan=z='min(zoom+0.0008,1.12)':d=1:s=1920x1080:fps=25,format=yuv420p",
            "-c:v", "libx264", "-preset", "ultrafast", "-an", str(folder / target),
        )  # fmt: skip
        still.unlink()
    chords = "+".join(f"0.05*sin(2*PI*{f}*t)" for f in (220, 277.2, 329.6))
    ffmpeg("-f", "lavfi", "-i", f"aevalsrc={chords}:s=44100:d=70", str(folder / "music.wav"))
    (folder / "story.txt").write_text(STORY + "\n", encoding="utf-8")
    consent(folder)
    print(f"Sample for a narrated video in {folder}")


if __name__ == "__main__":
    main()
