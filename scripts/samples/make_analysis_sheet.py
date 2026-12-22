"""Write ``market_days.xlsx`` for the checkpoint of sprint 44 (S44-14): the sheet the owner
uploads in the sample of the candle maker, to ask Tara about it.

Run: ``backend/.venv/Scripts/python scripts/samples/make_analysis_sheet.py OUTDIR``. OUTDIR is a
scratch folder outside the repo; the sheet is never kept in the repo. Eight made-up market days
(the Sundays before today) with the place, the visitors, the pieces sold and the sales in rupees,
and one "Total" row at the end, as owners often write it. Every place and number is made up.
"""

from __future__ import annotations

import sys
from datetime import date, timedelta
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Font

ROOT = Path(__file__).resolve().parents[2]
NAME = "market_days.xlsx"
HEADERS = ("Day", "Place", "Visitors", "Pieces", "Sales (₹)")
PLACES = ("Sunday haat", "Lake road market", "Riverside fair", "Old town square")
# Visitors and pieces sold, oldest day first; a piece sells for about ₹400
DAYS = ((120, 9), (95, 7), (180, 15), (140, 11), (110, 8), (200, 17), (150, 12), (130, 10))
PRICES = (400, 420, 380, 400, 450, 390, 410, 400)


def rows(today: date) -> list[tuple]:
    """The eight days, oldest first, and the total row."""
    last_sunday = today - timedelta(days=(today.weekday() + 1) % 7 or 7)
    made = []
    for number, ((visitors, pieces), price) in enumerate(zip(DAYS, PRICES, strict=True)):
        day = last_sunday - timedelta(weeks=len(DAYS) - 1 - number)
        made.append((day, PLACES[number % len(PLACES)], visitors, pieces, pieces * price))
    total = ("Total", "", *(sum(row[column] for row in made) for column in (2, 3, 4)))
    return [*made, total]


def write(outdir: Path, today: date | None = None) -> Path:
    outdir = outdir.resolve()
    if outdir == ROOT or ROOT in outdir.parents:
        raise SystemExit("Give a scratch folder outside the repo: the sheet is not kept in it.")
    outdir.mkdir(parents=True, exist_ok=True)
    book = Workbook()
    sheet = book.active
    sheet.title = "Market days"
    sheet.append(HEADERS)
    for cell in sheet[1]:
        cell.font = Font(bold=True)
    for row in rows(today or date.today()):
        sheet.append(row)
    for cell in sheet["A"][1:-1]:
        cell.number_format = "dd mmm yyyy"
    sheet[f"A{sheet.max_row}"].font = Font(bold=True)
    for letter, width in zip("ABCDE", (14, 20, 10, 10, 12), strict=True):
        sheet.column_dimensions[letter].width = width
    path = outdir / NAME
    book.save(path)
    return path


def main() -> None:
    if len(sys.argv) != 2:
        raise SystemExit("Run: make_analysis_sheet.py OUTDIR")
    print(f"Wrote {write(Path(sys.argv[1]))}.")


if __name__ == "__main__":
    main()
