"""The functions of the analysis: pure pandas and numpy, no database, no model (sprint 44).

A function takes a table (a frame read by ``datasets``), settings from the lists in
``catalog/analysis/functions.json``, and gives a ``Result``: a table, a chart spec and fact
lines. Every number of an answer is in a fact line, written by code from
``catalog/analysis/words.json``. The model only picks the function and its settings, and later
writes sentences from the fact lines (D31, D122).
"""

from __future__ import annotations

import json
from calendar import monthrange
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date, timedelta
from functools import cache
from typing import Any

import numpy as np
import pandas as pd
from dateutil.relativedelta import relativedelta
from pydantic import BaseModel, ConfigDict

from app.core.money import format_money
from app.engine.catalog.paths import catalog_file
from app.engine.tools.analysis.datasets import DatasetDoc

# At most this many rows of a result table are kept
MOST_ROWS = 500
# A share chart shows at most this many parts; the rest are "Others"
MOST_PARTS = 6
MOST_LINES = 5
FORECAST_LEAST = 4
SEASON = {"week": 52, "month": 12}
HISTORY = 12


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class FunctionDoc(_Strict):
    key: str
    label: str
    answers: str
    chart: str
    # name -> "required" | "optional"
    settings: dict[str, str]
    defaults: dict[str, Any] = {}


class Vocabulary(_Strict):
    period: tuple[str, ...]
    grain: tuple[str, ...]
    how: tuple[str, ...]
    against: tuple[str, ...]
    ranges: dict[str, tuple[int, int]]
    measure_kinds: tuple[str, ...]
    by_kinds: tuple[str, ...]


class _File(_Strict):
    version: int
    vocabulary: Vocabulary
    functions: tuple[FunctionDoc, ...]


@cache
def _file() -> _File:
    path = catalog_file("analysis", "functions.json")
    return _File.model_validate_json(path.read_text(encoding="utf-8"))


def function_docs() -> dict[str, FunctionDoc]:
    return {each.key: each for each in _file().functions}


def vocabulary() -> Vocabulary:
    return _file().vocabulary


@cache
def words(language: str) -> dict[str, Any]:
    path = catalog_file("analysis", "words.json")
    facts = json.loads(path.read_text(encoding="utf-8"))["facts"]
    return facts.get(language) or facts["en"]


@dataclass(frozen=True)
class FactLine:
    """One sentence that code made, with the thing it is about (a name, or none). ``contact``:
    the name is a person or a business, so the model sees an alias for it."""

    text: str
    about: str | None = None
    contact: bool = False


@dataclass
class Result:
    table: list[dict[str, Any]] = field(default_factory=list)
    columns: list[dict[str, str]] = field(default_factory=list)
    chart: dict[str, Any] = field(default_factory=dict)
    facts: list[FactLine] = field(default_factory=list)
    empty: bool = False
    note: str = ""
    # The answer is a guess, and every place that shows it must say so
    guess: bool = False


# --- Periods ---------------------------------------------------------------------------------


def _quarter_start(day: date) -> date:
    return date(day.year, 3 * ((day.month - 1) // 3) + 1, 1)


def _month_end(day: date) -> date:
    return date(day.year, day.month, monthrange(day.year, day.month)[1])


def monday_of(day: date) -> date:
    return day - timedelta(days=day.weekday())


def period_range(period: str, today: date) -> tuple[date | None, date | None]:
    """The first and the last day of a period, both included. ``all``: no cut."""
    if period == "all":
        return None, None
    if period.startswith("last_") and period.endswith("_days"):
        days = int(period.split("_")[1])
        return today - timedelta(days=days - 1), today
    if period == "last_8_weeks":
        return monday_of(today) - timedelta(weeks=7), today
    if period == "this_month":
        return today.replace(day=1), today
    if period == "last_month":
        last = today.replace(day=1) - timedelta(days=1)
        return last.replace(day=1), last
    if period == "this_quarter":
        return _quarter_start(today), today
    if period == "last_quarter":
        first = _quarter_start(today) - relativedelta(months=3)
        return first, _quarter_start(today) - timedelta(days=1)
    if period == "last_12_months":
        return today.replace(day=1) - relativedelta(months=11), today
    raise ValueError(f"No such period: {period}")


def previous_range(period: str, today: date, against: str) -> tuple[date, date]:
    """The time to set a period against: the one before it, or the same one a year before."""
    first, last = period_range(period, today)
    if first is None or last is None:
        raise ValueError("The whole time has nothing before it.")
    if against == "same_period_last_year":
        return first - relativedelta(years=1), last - relativedelta(years=1)
    if period in ("this_month", "last_month"):
        before = first - relativedelta(months=1)
        if period == "last_month":
            return before, _month_end(before)
        return before, before + (last - first)
    if period in ("this_quarter", "last_quarter"):
        before = first - relativedelta(months=3)
        return before, before + (last - first)
    length = (last - first).days + 1
    return first - timedelta(days=length), first - timedelta(days=1)


def needed_range(
    function: str, settings: dict[str, Any], today: date
) -> tuple[date | None, date | None]:
    """The days the function must read: the period, both periods of a comparison, or all."""
    period = settings.get("period") or function_docs()[function].defaults.get("period", "all")
    if function == "forecast_simple":
        return None, today
    if function == "compare_periods":
        now = period_range(period, today)
        before = previous_range(period, today, settings.get("against", "previous_period"))
        return min(now[0], before[0]), max(now[1], before[1])
    return period_range(period, today)


# --- Checking a choice -----------------------------------------------------------------------


def check_choice(
    doc: DatasetDoc, function: str, settings: dict[str, Any], values: dict[str, list[str]]
) -> list[str]:
    """What is wrong with a choice of function and settings. Empty: it can run."""
    functions = function_docs()
    if function not in functions:
        return [f"function: {function!r} is not in the list."]
    spec, vocab = functions[function], vocabulary()
    problems: list[str] = []
    for name in settings:
        if name not in spec.settings:
            problems.append(f"settings: {function} has no setting {name!r}.")
    for name, need in spec.settings.items():
        if need == "required" and settings.get(name) in (None, ""):
            problems.append(f"settings: {function} needs {name!r}.")
    for name, allowed in (("period", vocab.period), ("grain", vocab.grain), ("how", vocab.how)):
        if name in settings and settings[name] not in allowed:
            problems.append(f"settings.{name}: {settings[name]!r} is not one of {list(allowed)}.")
    if "against" in settings and settings["against"] not in vocab.against:
        problems.append(f"settings.against: not one of {list(vocab.against)}.")
    if function == "compare_periods" and settings.get("period") == "all":
        problems.append("settings.period: a comparison needs a period that has one before it.")
    if function == "forecast_simple" and settings.get("grain", "week") == "day":
        problems.append("settings.grain: a rough guess is by week or month.")
    for name, (low, high) in vocab.ranges.items():
        if name in settings:
            number = settings[name]
            if not isinstance(number, int) or isinstance(number, bool) or not low <= number <= high:
                problems.append(f"settings.{name}: a whole number from {low} to {high}.")
    if "lowest" in settings and not isinstance(settings["lowest"], bool):
        problems.append("settings.lowest: true or false.")
    measure = settings.get("measure")
    if measure not in (None, ""):
        column = doc.column(measure)
        if measure != "count" and (column is None or column.kind not in vocab.measure_kinds):
            problems.append(f"settings.measure: {measure!r} is not a number column of {doc.key}.")
    elif spec.settings.get("measure") == "optional" and settings.get("how", "sum") != "count":
        problems.append("settings.measure: needed unless how is count.")
    by = settings.get("by")
    if by not in (None, ""):
        column = doc.column(by)
        if column is None or column.kind not in vocab.by_kinds:
            problems.append(f"settings.by: {by!r} is not a list column of {doc.key}.")
    only = settings.get("only")
    if only not in (None, {}):
        if not isinstance(only, dict) or len(only) > 2:
            problems.append("settings.only: at most two columns, as {column: value}.")
        else:
            for column_key, value in only.items():
                column = doc.column(column_key)
                if column is None or column.kind not in ("list", "contact"):
                    problems.append(f"settings.only: {column_key!r} is not a list column.")
                elif column.kind == "list" and str(value) not in values.get(column_key, []):
                    problems.append(f"settings.only: {value!r} is not a value of {column_key!r}.")
    if function == "funnel" and not doc.stages:
        problems.append(f"function: {doc.key} has no steps for a funnel.")
    if function == "repeat_customers" and not any(each.kind == "contact" for each in doc.columns):
        problems.append(f"function: {doc.key} has nobody to count.")
    if function == "earnings_an_hour":
        kinds = {each.kind for each in doc.columns}
        if not {"money", "hours"} <= kinds:
            problems.append(f"function: {doc.key} has no money and hours to work out.")
    return problems


# --- Formatting ------------------------------------------------------------------------------


@dataclass(frozen=True)
class Context:
    frame: pd.DataFrame
    doc: DatasetDoc
    settings: dict[str, Any]
    today: date
    language: str = "en"
    currency: str = "INR"

    @property
    def w(self) -> dict[str, Any]:
        return words(self.language)

    def get(self, name: str) -> Any:
        return self.settings.get(name)

    def with_settings(self, **more: Any) -> Context:
        return Context(
            self.frame,
            self.doc,
            {**self.settings, **more},
            self.today,
            self.language,
            self.currency,
        )


def _plain(number: float, places: int = 2) -> str:
    rounded = round(float(number), places)
    if rounded == int(rounded):
        return f"{int(rounded):,}"
    return f"{rounded:,.{places}f}".rstrip("0").rstrip(".")


def percent_text(value: float) -> str:
    """No decimals above 10%, one below."""
    value = abs(float(value))
    return str(int(round(value))) if value >= 10 else _plain(value, 1)


def fmt(ctx: Context, value: float | None, unit: str) -> str:
    if value is None or (isinstance(value, float) and np.isnan(value)):
        return "-"
    if unit == "money":
        minor = int(round(float(value)))
        if abs(minor) >= 10_000:
            minor = int(round(minor / 100.0)) * 100
        return format_money(minor, ctx.currency)
    if unit == "hours":
        return f"{_plain(value, 1)} {ctx.w['unit_hours']}"
    if unit == "minutes":
        return f"{_plain(value, 1)} {ctx.w['unit_minutes']}"
    if unit == "percent":
        return f"{percent_text(value)}%"
    return _plain(value, 1 if abs(float(value)) >= 100 else 2)


def _unit(doc: DatasetDoc, measure: str | None) -> str:
    if not measure or measure == "count":
        return "count"
    column = doc.column(measure)
    return "number" if column is None or column.kind == "text" else column.kind


def _kind_of(unit: str) -> str:
    return "number" if unit == "count" else unit


def _measure_words(ctx: Context, how: str) -> str:
    measure = ctx.get("measure")
    if how == "count" or not measure or measure == "count":
        return ctx.w["records"]
    return ctx.doc.column(measure).label.lower()


# --- Preparing the rows ----------------------------------------------------------------------


def _rows(ctx: Context, period: str | None = None, window: tuple | None = None) -> pd.DataFrame:
    """The rows of the period (or of ``window``) with the ``only`` cut."""
    frame = ctx.frame
    day = ctx.doc.date
    first, last = window if window else period_range(period or "all", ctx.today)
    if day and first is not None:
        frame = frame[frame[day] >= pd.Timestamp(first)]
    if day and last is not None:
        frame = frame[frame[day] <= pd.Timestamp(last)]
    for column, value in (ctx.get("only") or {}).items():
        frame = frame[frame[column].astype(str) == str(value)]
    return frame


def _numbers(ctx: Context, frame: pd.DataFrame) -> pd.Series:
    measure = ctx.get("measure")
    if not measure or measure == "count":
        return pd.Series(1.0, index=frame.index)
    return pd.to_numeric(frame[measure], errors="coerce").astype("float64")


def _how(ctx: Context) -> str:
    how = ctx.get("how") or "sum"
    return "count" if ctx.get("measure") in (None, "", "count") else how


def _aggregate(values: pd.Series, how: str) -> float:
    if how == "count":
        return float(values.count()) if len(values) else 0.0
    if how == "average":
        return float(values.mean()) if values.notna().any() else 0.0
    return float(values.sum())


def _groups(ctx: Context, frame: pd.DataFrame, by: str) -> pd.DataFrame:
    """One row a value of the ``by`` column: its number."""
    how = _how(ctx)
    work = pd.DataFrame({"name": frame[by].astype("object"), "v": _numbers(ctx, frame)})
    work = work[work["name"].notna()]
    grouped = work.groupby("name", sort=False)["v"]
    value = (
        grouped.count() if how == "count" else grouped.mean() if how == "average" else grouped.sum()
    )
    return pd.DataFrame({"name": value.index.astype(str), "value": value.to_numpy(dtype="float64")})


def _is_contact(ctx: Context, column: str | None) -> bool:
    found = ctx.doc.column(column) if column else None
    return bool(found and found.kind == "contact")


def _chart(
    kind: str, ctx: Context, labels: list[str], series: list[dict[str, Any]], unit: str, **more: Any
) -> dict[str, Any]:
    function = ctx.settings.get("_function", "")
    return {
        "type": kind,
        "title": function_docs()[function].label if function in function_docs() else "",
        "labels": labels,
        "series": series,
        "unit": unit,
        **more,
    }


def _one(label: str, values: list[float], kind: str = "actual", guess: list[bool] | None = None):
    return {
        "label": label,
        "values": [round(float(each), 4) for each in values],
        "kind": kind,
        "guess": guess if guess is not None else [False] * len(values),
    }


def _no_chart() -> dict[str, Any]:
    return {"type": "table", "title": "", "labels": [], "series": [], "unit": "count"}


def _empty(ctx: Context) -> Result:
    return Result(facts=[FactLine(ctx.w["empty"])], empty=True, chart=_no_chart())


def _value_of(unit: str, value: float) -> float | int:
    return int(round(value)) if unit == "money" else round(float(value), 2)


# --- Buckets by day, week or month -----------------------------------------------------------


def _bucket_start(day: date, grain: str) -> date:
    if grain == "week":
        return monday_of(day)
    if grain == "month":
        return day.replace(day=1)
    return day


def _next_bucket(start: date, grain: str) -> date:
    if grain == "week":
        return start + timedelta(weeks=1)
    if grain == "month":
        return start + relativedelta(months=1)
    return start + timedelta(days=1)


def _bucket_label(start: date, grain: str) -> str:
    if grain == "month":
        return start.strftime("%b %Y")
    return f"{start.day} {start.strftime('%b')}"


@dataclass
class Series:
    starts: list[date]
    values: list[float]
    full: list[bool]

    @property
    def full_values(self) -> list[float]:
        return [value for value, ok in zip(self.values, self.full, strict=True) if ok]


def _series(ctx: Context, frame: pd.DataFrame, grain: str, window: tuple) -> Series | None:
    """The measure by day, week or month, with empty ones as zero. A bucket that is not over, or
    that the period cuts at its start, is not full."""
    day = ctx.doc.date
    stamps = frame[day].dropna()
    if stamps.empty:
        return None
    first = window[0] or stamps.min().date()
    last = window[1] or stamps.max().date()
    how = _how(ctx)
    work = pd.DataFrame({"day": frame[day], "v": _numbers(ctx, frame)}).dropna(subset=["day"])
    work["start"] = work["day"].dt.date.map(lambda each: _bucket_start(each, grain))
    sums = {start: _aggregate(group["v"], how) for start, group in work.groupby("start")}
    starts, values, full = [], [], []
    cursor = _bucket_start(first, grain)
    while cursor <= last:
        upcoming = _next_bucket(cursor, grain)
        over = upcoming - timedelta(days=1) < ctx.today
        cut = window[0] is not None and cursor < window[0]
        starts.append(cursor)
        values.append(sums.get(cursor, 0.0))
        full.append(over and not cut)
        cursor = upcoming
    return Series(starts, values, full)


def _change(
    ctx: Context, first: float, last: float, unit: str, which: str, grain_one: str = ""
) -> list[FactLine]:
    """How much more or less, and the percent. ``which``: ``trend`` or ``compare``."""
    w = ctx.w
    if first == last:
        return [FactLine(w[f"{which}_same"])]
    if first == 0:
        return [FactLine(w[f"{which}_from_nothing"].format(grain_one=grain_one))]
    key = f"{which}_more" if last > first else f"{which}_less"
    return [
        FactLine(
            w[key].format(
                diff=fmt(ctx, abs(last - first), unit),
                percent=percent_text((last - first) / first * 100),
            )
        )
    ]


def _grain_words(ctx: Context, grain: str) -> tuple[str, str]:
    one, many = ctx.w["grains"][grain]
    return one, many


# --- The functions ---------------------------------------------------------------------------


def total(ctx: Context) -> Result:
    period = ctx.get("period") or "all"
    rows = _rows(ctx, period)
    if rows.empty:
        return _empty(ctx)
    how = _how(ctx)
    unit = "count" if how == "count" else _unit(ctx.doc, ctx.get("measure"))
    w, by = ctx.w, ctx.get("by")
    measure_words = _measure_words(ctx, how)
    period_words = w["periods"][period]
    kind = _kind_of(unit)
    if not by:
        value = _aggregate(_numbers(ctx, rows), how)
        text = w["total_all"].format(
            how=w["hows"][how],
            measure=measure_words,
            period=period_words,
            value=fmt(ctx, value, unit),
        )
        return Result(
            table=[{"label": measure_words, "value": _value_of(unit, value)}],
            columns=[
                {"key": "label", "label": "What", "kind": "text"},
                {"key": "value", "label": "Number", "kind": kind},
            ],
            chart=_chart("table", ctx, [], [], unit),
            facts=[FactLine(text)],
        )
    groups = _groups(ctx, rows, by).sort_values("value", ascending=False, kind="stable")
    contact = _is_contact(ctx, by)
    facts = [
        FactLine(
            w["total_group"].format(
                group=name,
                how_lower=w["hows"][how].lower(),
                measure=measure_words,
                period=period_words,
                value=fmt(ctx, value, unit),
            ),
            name,
            contact,
        )
        for name, value in zip(
            groups["name"][:MOST_LINES], groups["value"][:MOST_LINES], strict=False
        )
    ]
    shown = groups.head(10)
    return Result(
        table=[
            {"name": name, "value": _value_of(unit, value)}
            for name, value in zip(
                groups["name"][:MOST_ROWS], groups["value"][:MOST_ROWS], strict=False
            )
        ],
        columns=[
            {"key": "name", "label": ctx.doc.column(by).label, "kind": "text"},
            {"key": "value", "label": measure_words.capitalize(), "kind": kind},
        ],
        chart=_chart(
            "bar", ctx, list(shown["name"]), [_one(measure_words, list(shown["value"]))], unit
        ),
        facts=facts,
    )


def trend(ctx: Context) -> Result:
    grain = ctx.get("grain") or "week"
    window = period_range(ctx.get("period") or "last_8_weeks", ctx.today)
    rows = _rows(ctx, window=window)
    series = _series(ctx, rows, grain, window) if not rows.empty else None
    if series is None:
        return _empty(ctx)
    how = _how(ctx)
    unit = "count" if how == "count" else _unit(ctx.doc, ctx.get("measure"))
    measure_words = _measure_words(ctx, how)
    one, _ = _grain_words(ctx, grain)
    w = ctx.w
    labels = [_bucket_label(each, grain) for each in series.starts]
    facts: list[FactLine] = []
    full = [
        (label, value)
        for label, value, ok in zip(labels, series.values, series.full, strict=True)
        if ok
    ]
    if len(full) >= 2:
        (first_label, first), (last_label, last) = full[0], full[-1]
        facts.append(
            FactLine(
                w["trend_first_last"].format(
                    measure=measure_words.capitalize(),
                    grain=one,
                    grain_one=one,
                    first_label=first_label,
                    first_value=fmt(ctx, first, unit),
                    last_label=last_label,
                    last_value=fmt(ctx, last, unit),
                )
            )
        )
        facts += _change(ctx, first, last, unit, "trend", one)
        best_label, best = max(full, key=lambda each: each[1])
        facts.append(
            FactLine(
                w["trend_best"].format(grain_one=one, label=best_label, value=fmt(ctx, best, unit))
            )
        )
    elif full:
        facts.append(FactLine(w["trend_few"].format(grain_one=one)))
    if not series.full[-1]:
        facts.append(
            FactLine(
                w["trend_sofar"].format(
                    grain_one=one, label=labels[-1], value=fmt(ctx, series.values[-1], unit)
                )
            )
        )
    table = [
        {"label": label, "value": _value_of(unit, value), "so_far": not ok}
        for label, value, ok in zip(labels, series.values, series.full, strict=True)
    ]
    return Result(
        table=table[:MOST_ROWS],
        columns=[
            {"key": "label", "label": one.capitalize(), "kind": "text"},
            {"key": "value", "label": measure_words.capitalize(), "kind": _kind_of(unit)},
        ],
        chart=_chart(
            "line",
            ctx,
            labels,
            [_one(measure_words, series.values)],
            unit,
            so_far_last=not series.full[-1],
        ),
        facts=facts,
    )


def compare_periods(ctx: Context) -> Result:
    period = ctx.get("period")
    against = ctx.get("against") or "previous_period"
    now_window = period_range(period, ctx.today)
    before_window = previous_range(period, ctx.today, against)
    now_rows, before_rows = _rows(ctx, window=now_window), _rows(ctx, window=before_window)
    if now_rows.empty and before_rows.empty:
        return _empty(ctx)
    how = _how(ctx)
    unit = "count" if how == "count" else _unit(ctx.doc, ctx.get("measure"))
    now = _aggregate(_numbers(ctx, now_rows), how)
    before = _aggregate(_numbers(ctx, before_rows), how)
    w = ctx.w
    measure_words = _measure_words(ctx, how)
    facts = [
        FactLine(
            w["compare_now"].format(
                measure=measure_words.capitalize(),
                period=w["periods"][period],
                now=fmt(ctx, now, unit),
            )
        ),
        FactLine(
            w["compare_before"].format(against=w["against"][against], before=fmt(ctx, before, unit))
        ),
        *_change(ctx, before, now, unit, "compare"),
    ]
    labels = [w["against"][against], w["periods"][period].capitalize()]
    return Result(
        table=[
            {"label": labels[0], "value": _value_of(unit, before)},
            {"label": labels[1], "value": _value_of(unit, now)},
        ],
        columns=[
            {"key": "label", "label": "Time", "kind": "text"},
            {"key": "value", "label": measure_words.capitalize(), "kind": _kind_of(unit)},
        ],
        chart=_chart("bar", ctx, labels, [_one(measure_words, [before, now])], unit),
        facts=facts,
    )


def _named_lines(
    ctx: Context, key: str, rows: list[tuple[str, float]], total_value: float, unit: str, by: str
) -> list[FactLine]:
    w, how = ctx.w, _how(ctx)
    period_words = w["periods"][ctx.get("period") or "all"]
    measure_words = _measure_words(ctx, how)
    contact = _is_contact(ctx, by)
    lines = []
    for name, value in rows:
        if how == "average":
            text = w["total_group"].format(
                group=name,
                how_lower=w["hows"][how].lower(),
                measure=measure_words,
                period=period_words,
                value=fmt(ctx, value, unit),
            )
        else:
            text = w[key].format(
                name=name,
                value=fmt(ctx, value, unit),
                share=percent_text(value / total_value * 100 if total_value else 0),
                measure=measure_words,
                period=period_words,
            )
        lines.append(FactLine(text, name, contact))
    return lines


def _group_table(ctx: Context, by: str):
    rows = _rows(ctx, ctx.get("period") or "all")
    if rows.empty:
        return None
    groups = _groups(ctx, rows, by)
    return groups if not groups.empty else None


def top_n(ctx: Context) -> Result:
    by = ctx.get("by")
    groups = _group_table(ctx, by)
    if groups is None:
        return _empty(ctx)
    how = _how(ctx)
    unit = "count" if how == "count" else _unit(ctx.doc, ctx.get("measure"))
    lowest = bool(ctx.get("lowest"))
    everything = float(groups["value"].sum())
    ordered = groups.sort_values("value", ascending=lowest, kind="stable").head(ctx.get("n") or 5)
    picked = list(zip(ordered["name"], ordered["value"], strict=True))
    measure_words = _measure_words(ctx, how)
    return Result(
        table=[
            {
                "name": name,
                "value": _value_of(unit, value),
                "share": round(value / everything * 100, 2) if everything else 0,
            }
            for name, value in picked
        ],
        columns=[
            {"key": "name", "label": ctx.doc.column(by).label, "kind": "text"},
            {"key": "value", "label": measure_words.capitalize(), "kind": _kind_of(unit)},
            {"key": "share", "label": "Share", "kind": "percent"},
        ],
        chart=_chart(
            "bar",
            ctx,
            [name for name, _ in picked],
            [_one(measure_words, [value for _, value in picked])],
            unit,
            lowest_first=lowest,
        ),
        facts=_named_lines(ctx, "top_line", picked, everything, unit, by),
    )


def share(ctx: Context) -> Result:
    period = ctx.get("period") or "all"
    by = ctx.get("by")
    groups = _group_table(ctx, by)
    how = _how(ctx)
    if groups is None or float(groups["value"].sum()) <= 0:
        return _empty(ctx)
    unit = "count" if how == "count" else _unit(ctx.doc, ctx.get("measure"))
    everything = float(groups["value"].sum())
    ordered = groups.sort_values("value", ascending=False, kind="stable")
    parts = list(zip(ordered["name"], ordered["value"], strict=True))
    others = 0.0
    if len(parts) > MOST_PARTS:
        others = float(sum(value for _, value in parts[MOST_PARTS - 1 :]))
        parts = parts[: MOST_PARTS - 1]
    lines = _named_lines(
        ctx.with_settings(how="sum" if how != "count" else "count"),
        "share_line",
        parts,
        everything,
        unit,
        by,
    )
    w = ctx.w
    if others:
        lines.append(
            FactLine(
                w["share_others"].format(
                    value=fmt(ctx, others, unit),
                    share=percent_text(others / everything * 100),
                    measure=_measure_words(ctx, how),
                    period=w["periods"][period],
                )
            )
        )
        parts.append((w["others"], others))
    measure_words = _measure_words(ctx, how)
    return Result(
        table=[
            {
                "name": name,
                "value": _value_of(unit, value),
                "share": round(value / everything * 100, 2),
            }
            for name, value in parts
        ],
        columns=[
            {"key": "name", "label": ctx.doc.column(by).label, "kind": "text"},
            {"key": "value", "label": measure_words.capitalize(), "kind": _kind_of(unit)},
            {"key": "share", "label": "Share", "kind": "percent"},
        ],
        chart=_chart(
            "donut",
            ctx,
            [name for name, _ in parts],
            [_one(measure_words, [value for _, value in parts])],
            unit,
        ),
        facts=lines,
    )


def moving_average(ctx: Context) -> Result:
    grain = ctx.get("grain") or "week"
    size = ctx.get("window") or 4
    window = period_range(ctx.get("period") or "last_12_months", ctx.today)
    rows = _rows(ctx, window=window)
    series = _series(ctx, rows, grain, window) if not rows.empty else None
    if series is None:
        return _empty(ctx)
    how = _how(ctx)
    unit = "count" if how == "count" else _unit(ctx.doc, ctx.get("measure"))
    measure_words = _measure_words(ctx, how)
    one, many = _grain_words(ctx, grain)
    labels = [_bucket_label(each, grain) for each in series.starts]
    average = pd.Series(series.values).rolling(size, min_periods=size).mean()
    shown = [None if np.isnan(each) else float(each) for each in average]
    last_full = max((i for i, ok in enumerate(series.full) if ok), default=None)
    if last_full is None or shown[last_full] is None:
        return _empty(ctx)
    facts = [
        FactLine(
            ctx.w["ma_line"].format(
                measure=measure_words.capitalize(),
                grain=one,
                grain_one=one,
                grains=many,
                last=fmt(ctx, series.values[last_full], unit),
                window=size,
                average=fmt(ctx, shown[last_full], unit),
            )
        )
    ]
    return Result(
        table=[
            {
                "label": label,
                "value": _value_of(unit, value),
                "average": None if avg is None else _value_of(unit, avg),
            }
            for label, value, avg in zip(labels, series.values, shown, strict=True)
        ][:MOST_ROWS],
        columns=[
            {"key": "label", "label": one.capitalize(), "kind": "text"},
            {"key": "value", "label": measure_words.capitalize(), "kind": _kind_of(unit)},
            {"key": "average", "label": "Moving average", "kind": _kind_of(unit)},
        ],
        chart=_chart(
            "line",
            ctx,
            labels,
            [
                _one(measure_words, series.values),
                _one("Moving average", [0 if each is None else each for each in shown], "average"),
            ],
            unit,
        ),
        facts=facts,
    )


def forecast_simple(ctx: Context) -> Result:
    grain = ctx.get("grain") or "week"
    ahead = ctx.get("ahead") or 4
    window = (None, ctx.today)
    rows = _rows(ctx, window=window)
    series = _series(ctx, rows, grain, window) if not rows.empty else None
    one, many = _grain_words(ctx, grain)
    if series is None or len(series.full_values) < FORECAST_LEAST:
        return Result(
            facts=[FactLine(ctx.w["forecast_not_enough"].format(grains=many))],
            empty=True,
            guess=True,
            chart=_no_chart(),
        )
    how = _how(ctx)
    unit = "count" if how == "count" else _unit(ctx.doc, ctx.get("measure"))
    measure_words = _measure_words(ctx, how)
    # Only the weeks or months that are over: the one that goes on is not a full one
    done = [
        (start, value)
        for start, value, ok in zip(series.starts, series.values, series.full, strict=True)
        if ok
    ]
    history = [value for _, value in done]
    season = SEASON[grain]
    if len(history) >= 2 * season:
        guessed = [history[len(history) + step - season] for step in range(ahead)]
        method = ctx.w["forecast_method_season"].format(grain_one=one)
        used = len(history)
    else:
        recent = history[-HISTORY:]
        slope, intercept = np.polyfit(np.arange(len(recent)), np.array(recent, dtype="float64"), 1)
        guessed = [slope * (len(recent) + step) + intercept for step in range(ahead)]
        method = ctx.w["forecast_method_line"]
        used = len(recent)
    guessed = [max(0.0, float(each)) for each in guessed]
    if unit == "money":
        guessed = [float(round(each)) for each in guessed]
    cursor = done[-1][0]
    future = []
    for _ in range(ahead):
        cursor = _next_bucket(cursor, grain)
        future.append(cursor)
    past = done[-HISTORY:]
    labels = [_bucket_label(start, grain) for start, _ in past] + [
        _bucket_label(start, grain) for start in future
    ]
    actual = [value for _, value in past] + [0.0] * ahead
    guess_values = [0.0] * len(past) + guessed
    flags = [False] * len(past) + [True] * ahead
    w = ctx.w
    facts = [
        FactLine(
            w["forecast_range"].format(
                count=ahead,
                grains=many,
                grain_one=one,
                low=fmt(ctx, min(guessed), unit),
                high=fmt(ctx, max(guessed), unit),
            )
        ),
        FactLine(
            w["forecast_total"].format(count=ahead, grains=many, total=fmt(ctx, sum(guessed), unit))
        ),
        FactLine(w["forecast_history"].format(count=used, grains=many, method=method)),
    ]
    table = [
        {
            "label": label,
            "value": _value_of(unit, guess_values[i] if flag else actual[i]),
            "guess": flag,
        }
        for i, (label, flag) in enumerate(zip(labels, flags, strict=True))
    ]
    return Result(
        table=table,
        columns=[
            {"key": "label", "label": one.capitalize(), "kind": "text"},
            {"key": "value", "label": measure_words.capitalize(), "kind": _kind_of(unit)},
            {"key": "guess", "label": w["guess_label"].capitalize(), "kind": "text"},
        ],
        chart=_chart(
            "line",
            ctx,
            labels,
            [
                _one(measure_words, actual, "actual", [False] * len(labels)),
                _one(w["guess_label"].capitalize(), guess_values, "guess", flags),
            ],
            unit,
        ),
        facts=facts,
        guess=True,
    )


def outliers(ctx: Context) -> Result:
    rows = _rows(ctx, ctx.get("period") or "all")
    if rows.empty:
        return _empty(ctx)
    by = ctx.get("by")
    unit = _unit(ctx.doc, ctx.get("measure"))
    plain = ctx.with_settings(how="sum")
    if by:
        groups = _groups(plain, rows, by)
    else:
        work = pd.DataFrame(
            {"name": rows[ctx.doc.date].dt.strftime("%Y-%m-%d"), "v": _numbers(ctx, rows)}
        )
        summed = work.groupby("name", sort=True)["v"].sum()
        groups = pd.DataFrame(
            {"name": summed.index.astype(str), "value": summed.to_numpy(dtype="float64")}
        )
    if len(groups) < 4:
        return _empty(ctx)
    median = float(groups["value"].median())
    away = (groups["value"] - median).abs()
    mad = float(away.median())
    if mad > 0:
        flagged = groups[away > 3 * mad]
    else:
        odd = groups[away > 0]
        flagged = odd if len(odd) <= max(1, len(groups) // 5) else odd.iloc[0:0]
    flagged = flagged.assign(away=away[flagged.index]).sort_values("away", ascending=False)
    measure_words = _measure_words(ctx, "sum")
    w = ctx.w
    contact = bool(by) and _is_contact(ctx, by)
    if flagged.empty:
        facts = [FactLine(w["outlier_none"].format(median=fmt(ctx, median, unit)))]
        shown = groups.sort_values("value", ascending=False).head(5)
    else:
        facts = [
            FactLine(
                w["outlier_line"].format(
                    name=name, value=fmt(ctx, value, unit), median=fmt(ctx, median, unit)
                ),
                name,
                contact,
            )
            for name, value in zip(
                flagged["name"][:MOST_LINES], flagged["value"][:MOST_LINES], strict=False
            )
        ]
        shown = flagged.head(10)
    odd_names = set(flagged["name"])
    return Result(
        table=[
            {"name": name, "value": _value_of(unit, value), "odd": name in odd_names}
            for name, value in zip(
                groups["name"][:MOST_ROWS], groups["value"][:MOST_ROWS], strict=False
            )
        ],
        columns=[
            {"key": "name", "label": ctx.doc.column(by).label if by else "Day", "kind": "text"},
            {"key": "value", "label": measure_words.capitalize(), "kind": _kind_of(unit)},
            {"key": "odd", "label": "Far from the usual", "kind": "text"},
        ],
        chart=_chart(
            "bar", ctx, list(shown["name"]), [_one(measure_words, list(shown["value"]))], unit
        ),
        facts=facts,
    )


def pareto(ctx: Context) -> Result:
    period = ctx.get("period") or "all"
    by = ctx.get("by")
    plain = ctx.with_settings(how="sum")
    groups = _group_table(plain, by)
    if groups is None:
        return _empty(ctx)
    groups = groups.sort_values("value", ascending=False, kind="stable")
    everything = float(groups["value"].sum())
    if everything <= 0:
        return _empty(ctx)
    running = groups["value"].cumsum() / everything * 100
    enough = int((running < 80).sum()) + 1
    unit = _unit(ctx.doc, ctx.get("measure"))
    measure_words = _measure_words(plain, "sum")
    w = ctx.w
    top = list(zip(groups["name"][:MOST_LINES], groups["value"][:MOST_LINES], strict=False))
    facts = [
        FactLine(
            w["pareto_head"].format(
                count=enough,
                all=len(groups),
                share=percent_text(float(running.iloc[enough - 1])),
                measure=measure_words,
                period=w["periods"][period],
            )
        ),
        *_named_lines(plain, "pareto_line", top, everything, unit, by),
    ]
    shown = groups.head(15)
    return Result(
        table=[
            {
                "name": name,
                "value": _value_of(unit, value),
                "share": round(value / everything * 100, 2),
                "running": round(float(run), 2),
            }
            for name, value, run in zip(
                groups["name"][:MOST_ROWS],
                groups["value"][:MOST_ROWS],
                running[:MOST_ROWS],
                strict=False,
            )
        ],
        columns=[
            {"key": "name", "label": ctx.doc.column(by).label, "kind": "text"},
            {"key": "value", "label": measure_words.capitalize(), "kind": _kind_of(unit)},
            {"key": "share", "label": "Share", "kind": "percent"},
            {"key": "running", "label": "Running share", "kind": "percent"},
        ],
        chart=_chart(
            "bar", ctx, list(shown["name"]), [_one(measure_words, list(shown["value"]))], unit
        ),
        facts=facts,
    )


def funnel(ctx: Context) -> Result:
    rows = _rows(ctx, ctx.get("period") or "all")
    stages = ctx.doc.stages
    if rows.empty or not stages:
        return _empty(ctx)
    counts = [int(rows[stage].notna().sum()) for stage in stages]
    w = ctx.w
    facts, table = [], []
    for index, (stage, count) in enumerate(zip(stages, counts, strict=True)):
        label = ctx.doc.column(stage).label
        if index == 0:
            facts.append(FactLine(w["funnel_first"].format(stage=label, count=count)))
            table.append({"stage": label, "count": count, "share": None})
        else:
            kept = count / counts[index - 1] * 100 if counts[index - 1] else 0
            facts.append(
                FactLine(
                    w["funnel_next"].format(stage=label, count=count, share=percent_text(kept))
                )
            )
            table.append({"stage": label, "count": count, "share": round(kept, 2)})
    return Result(
        table=table,
        columns=[
            {"key": "stage", "label": "Step", "kind": "text"},
            {"key": "count", "label": "How many", "kind": "number"},
            {"key": "share", "label": "Share of the step before", "kind": "percent"},
        ],
        chart=_chart(
            "bar", ctx, [row["stage"] for row in table], [_one("How many", counts)], "count"
        ),
        facts=facts,
    )


def repeat_customers(ctx: Context) -> Result:
    period = ctx.get("period") or "all"
    least = ctx.get("least_orders") or 2
    rows = _rows(ctx, period)
    contact = next(each.key for each in ctx.doc.columns if each.kind == "contact")
    if rows.empty:
        return _empty(ctx)
    money = next((each.key for each in ctx.doc.columns if each.kind == "money"), None)
    day = ctx.doc.date
    work = pd.DataFrame({"name": rows[contact], "day": rows[day] if day else pd.NaT})
    work["amount"] = pd.to_numeric(rows[money], errors="coerce").astype("float64") if money else 0.0
    work = work[work["name"].notna()]
    if work.empty:
        return _empty(ctx)
    summary = pd.DataFrame(
        {
            "orders": work.drop_duplicates(["name", "day"]).groupby("name").size(),
            "amount": work.groupby("name")["amount"].sum(),
            "first": work.groupby("name")["day"].min(),
            "last": work.groupby("name")["day"].max(),
        }
    )
    back = summary[summary["orders"] >= least].sort_values(
        ["orders", "amount"], ascending=False, kind="stable"
    )
    w = ctx.w
    everything = float(summary["amount"].sum())
    if back.empty:
        return Result(
            facts=[FactLine(w["repeat_none"].format(least=least, period=w["periods"][period]))],
            chart=_no_chart(),
            columns=[{"key": "name", "label": "Who", "kind": "text"}],
        )
    shared = float(back["amount"].sum()) / everything * 100 if everything else 0
    facts = [
        FactLine(
            w["repeat_head"].format(
                count=len(back),
                least=least,
                period=w["periods"][period],
                share=percent_text(shared),
            )
        )
    ]
    for name, row in list(back.iterrows())[:MOST_LINES]:
        facts.append(
            FactLine(
                w["repeat_line"].format(
                    name=name, orders=int(row["orders"]), amount=fmt(ctx, row["amount"], "money")
                ),
                str(name),
                True,
            )
        )
    return Result(
        table=[
            {
                "name": str(name),
                "orders": int(row["orders"]),
                "amount": int(round(row["amount"])),
                "first": row["first"].date().isoformat() if pd.notna(row["first"]) else None,
                "last": row["last"].date().isoformat() if pd.notna(row["last"]) else None,
            }
            for name, row in list(back.iterrows())[:MOST_ROWS]
        ],
        columns=[
            {"key": "name", "label": "Who", "kind": "text"},
            {"key": "orders", "label": "Orders", "kind": "number"},
            {"key": "amount", "label": "Amount", "kind": "money"},
            {"key": "first", "label": "First", "kind": "date"},
            {"key": "last", "label": "Last", "kind": "date"},
        ],
        chart=_chart("table", ctx, [], [], "count"),
        facts=facts,
    )


def earnings_an_hour(ctx: Context) -> Result:
    by = ctx.get("by")
    rows = _rows(ctx, ctx.get("period") or "all")
    if rows.empty:
        return _empty(ctx)
    money = next(each.key for each in ctx.doc.columns if each.kind == "money")
    hours = next(each.key for each in ctx.doc.columns if each.kind == "hours")
    work = pd.DataFrame(
        {
            "name": rows[by].astype("object"),
            "amount": pd.to_numeric(rows[money], errors="coerce").astype("float64"),
            "hours": pd.to_numeric(rows[hours], errors="coerce").astype("float64"),
        }
    )
    work = work[work["name"].notna()]
    left_out = int((work["hours"].isna() | (work["hours"] <= 0)).sum())
    work = work[work["hours"] > 0]
    w = ctx.w
    if work.empty:
        return Result(facts=[FactLine(w["earn_none"])], empty=True, chart=_no_chart())
    summed = work.groupby("name")[["amount", "hours"]].sum()
    summed["per_hour"] = summed["amount"] / summed["hours"]
    summed = summed.sort_values("per_hour", ascending=False, kind="stable")
    average = float(work["amount"].sum() / work["hours"].sum())
    contact = _is_contact(ctx, by)
    facts = [
        FactLine(
            w["earn_line"].format(
                name=name,
                per_hour=fmt(ctx, row["per_hour"], "money"),
                hours=_plain(row["hours"], 1),
            ),
            str(name),
            contact,
        )
        for name, row in list(summed.iterrows())[:8]
    ]
    facts.append(FactLine(w["earn_average"].format(per_hour=fmt(ctx, average, "money"))))
    note = ""
    if left_out:
        note = w["earn_left_out"].format(count=left_out, records=w["records"])
        facts.append(FactLine(note))
    return Result(
        table=[
            {
                "name": str(name),
                "per_hour": int(round(row["per_hour"])),
                "hours": round(float(row["hours"]), 2),
                "amount": int(round(row["amount"])),
            }
            for name, row in list(summed.iterrows())[:MOST_ROWS]
        ],
        columns=[
            {"key": "name", "label": ctx.doc.column(by).label, "kind": "text"},
            {"key": "per_hour", "label": "Earnings an hour", "kind": "money"},
            {"key": "hours", "label": "Hours", "kind": "hours"},
            {"key": "amount", "label": "Amount", "kind": "money"},
        ],
        chart=_chart(
            "bar",
            ctx,
            [str(each) for each in summed.index],
            [_one("Earnings an hour", list(summed["per_hour"]))],
            "money",
        ),
        facts=facts,
        note=note,
    )


FUNCTIONS: dict[str, Callable[[Context], Result]] = {
    "total": total,
    "trend": trend,
    "compare_periods": compare_periods,
    "top_n": top_n,
    "share": share,
    "moving_average": moving_average,
    "forecast_simple": forecast_simple,
    "outliers": outliers,
    "pareto": pareto,
    "funnel": funnel,
    "repeat_customers": repeat_customers,
    "earnings_an_hour": earnings_an_hour,
}


def run(
    function: str,
    frame: pd.DataFrame,
    doc: DatasetDoc,
    settings: dict[str, Any],
    *,
    today: date,
    language: str = "en",
    currency: str = "INR",
) -> Result:
    """Run one function on a table. The settings must have passed ``check_choice``."""
    defaults = function_docs()[function].defaults
    full = {
        **defaults,
        **{key: value for key, value in settings.items() if value not in (None, "")},
    }
    ctx = Context(frame, doc, {**full, "_function": function}, today, language, currency)
    result = FUNCTIONS[function](ctx)
    result.table = result.table[:MOST_ROWS]
    return result
