"""Write made-up exports of three platforms for the checkpoint of sprint 46 (S46-13): the files the
owner uploads on the Posts page (**Numbers**), so the social team reads its numbers.

Run: ``backend/.venv/Scripts/python scripts/samples/make_social_exports.py OUTDIR [TITLE ...]``.
OUTDIR is a scratch folder outside the repo; the files are never kept in the repo.

- ``Table data.csv``: as a video platform's studio writes it, a **Total** row first, then 12
  videos; 4 of them carry the titles of sample posts (by default the work of the sample studio's
  jobs that may be posted, from its data file; give up to 4 TITLEs to use the titles of the posts
  marked at the checkpoint instead). Those 4 are of the last 2 days, so they match posts marked
  posted today.
- ``Instagram posts.csv``: 8 posts with their links, kinds and numbers.
- ``LinkedIn posts.xlsx``: a note row, then 6 posts.

Every title, link and number is made up; the column names follow ``catalog/social/exports.json``.
"""

from __future__ import annotations

import csv
import io
import json
import sys
from datetime import date, timedelta
from pathlib import Path

from openpyxl import Workbook

ROOT = Path(__file__).resolve().parents[2]
STUDIO = ROOT / "backend" / "catalog" / "scenarios" / "made_up" / "orders" / "studio.json"
NAMES = {"youtube": "Table data.csv", "instagram": "Instagram posts.csv"}
LINKEDIN = "LinkedIn posts.xlsx"
# Made-up titles of the other posts of the exports
OTHER_TITLES = (
    "Five edits that make a talk easy to watch",
    "Before and after: colour of a short film",
    "How we cut a long talk into short clips",
    "Our desk on a busy Monday",
    "Three mistakes in a first video",
    "Sound that people keep listening to",
    "A day of editing in one minute",
    "What a good first frame does",
)
# Days before today of the 4 posts with the titles of sample posts (posted at the checkpoint)
SAMPLE_DAYS = (0, 1, 1, 2)


def sample_titles(studio: Path = STUDIO) -> list[str]:
    """The work of the jobs of the sample studio that may be posted: the names of their lines."""
    data = json.loads(studio.read_text(encoding="utf-8"))
    names = {price["key"]: price["name"] for price in data["prices"] if "key" in price}
    found = [
        names[line]
        for job in data["past"]["jobs"]
        if job.get("may_post")
        for line in job["lines"]
        if line in names
    ]
    return (found * 4)[:4]


def _us_day(day: date) -> str:
    """A day as these platforms write it, month first: 12/03/2026."""
    return f"{day.month:02d}/{day.day:02d}/{day.year}"


def _long_day(day: date) -> str:
    """A day as the video platform writes it: Dec 3, 2026."""
    return f"{day:%b} {day.day}, {day.year}"


def youtube_rows(today: date, titles: list[str]) -> list[list]:
    """The header, the Total row first, then 12 videos, newest first."""
    header = [
        "Content", "Video title", "Video publish time", "Duration", "Views",
        "Watch time (hours)", "Likes", "Comments", "Shares", "Subscribers",
    ]  # fmt: skip
    videos = []
    for number in range(12):
        if number < len(titles):
            title, ago = titles[number], SAMPLE_DAYS[number]
        else:
            title, ago = OTHER_TITLES[(number - len(titles)) % len(OTHER_TITLES)], 3 + number * 4
        seconds = 45 if number % 3 == 2 else 480 + number * 37
        views = 300 + (number * 517) % 2400
        videos.append(
            [
                f"vid{number:03d}sample",
                title,
                _long_day(today - timedelta(days=ago)),
                seconds,
                views,
                round(views * seconds / 3600 * 0.4, 1),
                views // 20,
                views // 120,
                views // 200,
                views // 300,
            ]
        )
    total = ["Total", "", "", "", *(sum(row[col] for row in videos) for col in range(4, 10))]
    total[5] = round(total[5], 1)
    return [header, total, *videos]


def instagram_rows(today: date) -> list[list]:
    header = [
        "Post ID", "Account username", "Description", "Duration (sec)", "Publish time",
        "Permalink", "Post type", "Views", "Reach", "Likes", "Shares", "Follows", "Comments",
        "Saves",
    ]  # fmt: skip
    kinds = ("IG reel", "IG image", "IG carousel", "IG reel")
    rows = []
    for number in range(8):
        kind = kinds[number % len(kinds)]
        views = 800 + (number * 911) % 5200 if kind == "IG reel" else 250 + (number * 173) % 900
        rows.append(
            [
                f"18000000000{number:04d}",
                "sample_studio",
                OTHER_TITLES[number % len(OTHER_TITLES)],
                30 if kind == "IG reel" else 0,
                f"{_us_day(today - timedelta(days=2 + number * 3))} 19:00",
                f"https://www.instagram.com/p/SAMPLE{number:03d}/",
                kind,
                views,
                int(views * 0.7),
                views // 15,
                views // 90,
                views // 400,
                views // 150,
                views // 60,
            ]
        )
    return [header, *rows]


def linkedin_rows(today: date) -> list[list]:
    header = [
        "Post title", "Post link", "Post type", "Posted by", "Created date", "Impressions",
        "Clicks", "Reactions", "Comments", "Reposts", "Engagement rate",
    ]  # fmt: skip
    rows = []
    for number in range(6):
        impressions = 400 + (number * 389) % 1800
        rows.append(
            [
                OTHER_TITLES[(number + 3) % len(OTHER_TITLES)],
                f"https://www.linkedin.com/feed/update/urn:li:activity:7000000000000{number:04d}/",
                "Video" if number % 2 == 0 else "Image",
                "Sample Studio",
                _us_day(today - timedelta(days=3 + number * 5)),
                impressions,
                impressions // 40,
                impressions // 25,
                impressions // 200,
                impressions // 300,
                f"{round(100 * (impressions // 25) / impressions, 1)}%",
            ]
        )
    return [header, *rows]


def _csv(rows: list[list]) -> bytes:
    text = io.StringIO(newline="")
    csv.writer(text).writerows(rows)
    # With a byte order mark, as spreadsheet programs write it
    return text.getvalue().encode("utf-8-sig")


def _xlsx(rows: list[list], path: Path) -> None:
    book = Workbook()
    sheet = book.active
    sheet.title = "All posts"
    sheet.append(["Made-up posts of a sample company"])
    for row in rows:
        sheet.append(row)
    book.save(path)


def write(outdir: Path, today: date | None = None, titles: list[str] | None = None) -> list[Path]:
    outdir = outdir.resolve()
    if outdir == ROOT or ROOT in outdir.parents:
        raise SystemExit("Give a scratch folder outside the repo: the files are not kept in it.")
    if titles is not None and not 1 <= len(titles) <= 4:
        raise SystemExit("Give at most 4 titles.")
    outdir.mkdir(parents=True, exist_ok=True)
    today = today or date.today()
    titles = titles or sample_titles()
    made = []
    for key, rows in (
        ("youtube", youtube_rows(today, titles)),
        ("instagram", instagram_rows(today)),
    ):
        path = outdir / NAMES[key]
        path.write_bytes(_csv(rows))
        made.append(path)
    path = outdir / LINKEDIN
    _xlsx(linkedin_rows(today), path)
    made.append(path)
    return made


def main() -> None:
    if len(sys.argv) < 2:
        raise SystemExit("Run: make_social_exports.py OUTDIR [TITLE ...]")
    for path in write(Path(sys.argv[1]), titles=sys.argv[2:] or None):
        print(f"Wrote {path}.")


if __name__ == "__main__":
    main()
