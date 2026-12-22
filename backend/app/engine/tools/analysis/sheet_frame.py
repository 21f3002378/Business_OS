"""Rows of a saved sheet as a pandas table, cut to a period (pandas lives only here)."""

from __future__ import annotations

from datetime import date
from typing import Any

import pandas as pd


def frame_of_sheet(
    rows: list[list[Any]], columns: list[dict], first: date | None, last: date | None
) -> pd.DataFrame:
    frame = pd.DataFrame(rows, columns=[c["key"] for c in columns])
    day = next((c["key"] for c in columns if c["kind"] == "date"), None)
    if day:
        stamps = pd.to_datetime(frame[day], errors="coerce")
        if first is not None:
            frame = frame[stamps >= pd.Timestamp(first)]
            stamps = stamps[frame.index]
        if last is not None:
            frame = frame[stamps <= pd.Timestamp(last)]
    return frame
