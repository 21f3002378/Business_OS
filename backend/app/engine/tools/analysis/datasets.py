"""Datasets: the tables that a question may be asked about.

A dataset is read-only, scoped to one company, and has typed columns that are described in
``catalog/analysis/datasets.json``. The core and the packs register how each one is read
(``Pack.datasets``). Nothing here knows an industry (D194).
"""

from __future__ import annotations

import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date
from functools import cache
from typing import Any, Literal

import pandas as pd
from pydantic import BaseModel, ConfigDict, Field

from app.core.task_kinds import NeedsHelp
from app.engine.catalog.paths import catalog_file

Kind = Literal["date", "list", "contact", "number", "money", "hours", "minutes", "percent", "text"]
# The most rows one read may give. More: ask about a shorter time (DuckDB stays in the backlog)
MOST_ROWS = 50_000
# A list column shows the model at most this many values
MOST_VALUES = 30
TOO_MANY = "There are too many records for one question. Ask about a shorter time."


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class ColumnDoc(_Strict):
    key: str = Field(pattern=r"^[a-z][a-z0-9_]{0,39}$")
    label: str = Field(min_length=1, max_length=60)
    kind: Kind


class DatasetDoc(_Strict):
    key: str = Field(pattern=r"^[a-z][a-z0-9_]{0,39}(:[0-9]{1,6})?$")
    label: str = Field(min_length=1, max_length=80)
    about: str = Field(min_length=1, max_length=400)
    # The column that says on which day a row happened; the period of a question cuts on it
    date: str | None = None
    columns: tuple[ColumnDoc, ...] = Field(min_length=1)
    # A funnel: the columns (dates) in the order a row goes through them
    stages: tuple[str, ...] = ()

    def column(self, key: str) -> ColumnDoc | None:
        return next((each for each in self.columns if each.key == key), None)

    def model_post_init(self, __context: Any) -> None:
        keys = [each.key for each in self.columns]
        if len(set(keys)) != len(keys):
            raise ValueError(f"{self.key}: a column is written twice.")
        if self.date and (self.column(self.date) is None or self.column(self.date).kind != "date"):
            raise ValueError(f"{self.key}: the day column must be a date column.")
        for stage in self.stages:
            if self.column(stage) is None or self.column(stage).kind != "date":
                raise ValueError(f"{self.key}: stage {stage!r} must be a date column.")


class _File(_Strict):
    version: int
    datasets: tuple[DatasetDoc, ...]


@cache
def docs() -> dict[str, DatasetDoc]:
    """The datasets of the data file, by key."""
    path = catalog_file("analysis", "datasets.json")
    loaded = _File.model_validate_json(path.read_text(encoding="utf-8"))
    return {each.key: each for each in loaded.datasets}


@dataclass(frozen=True)
class Dataset:
    """``read(company_id, first, last)`` gives a frame with exactly the columns of its data file.
    ``first`` and ``last`` cut on the day column (both included); None means no cut."""

    key: str
    # The key of the pack that must be used by the company; None for the core
    pack: str | None
    read: Callable[[uuid.UUID, date | None, date | None], pd.DataFrame]


@dataclass(frozen=True)
class DatasetInfo:
    """What the model may know of a dataset: no rows. ``doc`` has the columns."""

    doc: DatasetDoc
    pack: str | None
    # A sheet the owner uploaded: read from its own rows
    sheet_seq: int | None = None


_sets: dict[str, Dataset] = {}
# Other places that offer datasets of a company (uploaded sheets): company_id -> infos
_providers: list[Callable[[uuid.UUID], list[DatasetInfo]]] = []
_readers: list[Callable[[uuid.UUID, str, date | None, date | None], pd.DataFrame | None]] = []


def register_datasets(*sets: Dataset) -> None:
    for each in sets:
        if each.key not in docs():
            raise ValueError(f"Dataset {each.key!r} is not in catalog/analysis/datasets.json.")
        _sets[each.key] = each


def register_provider(
    infos: Callable[[uuid.UUID], list[DatasetInfo]],
    reader: Callable[[uuid.UUID, str, date | None, date | None], pd.DataFrame | None],
) -> None:
    """Uploaded sheets join in here: ``infos`` lists them, ``reader`` reads one by its key."""
    if infos not in _providers:
        _providers.append(infos)
        _readers.append(reader)


def registered() -> dict[str, Dataset]:
    return dict(_sets)


def datasets_for(company_id: uuid.UUID) -> list[DatasetInfo]:
    """The core datasets, those of the packs the company uses, and its active uploaded sheets."""
    from app.engine.packs import enabled_packs  # packs import this file

    used = set(enabled_packs(company_id))
    found = [
        DatasetInfo(docs()[each.key], each.pack)
        for each in _sets.values()
        if each.pack is None or each.pack in used
    ]
    for provider in _providers:
        found += provider(company_id)
    return found


def info_of(company_id: uuid.UUID, key: str) -> DatasetInfo | None:
    return next((each for each in datasets_for(company_id) if each.doc.key == key), None)


def read_dataset(
    company_id: uuid.UUID, key: str, first: date | None = None, last: date | None = None
) -> pd.DataFrame:
    """The rows of one dataset of this company. Not offered to it: a ``NeedsHelp``."""
    info = info_of(company_id, key)
    if info is None:
        raise NeedsHelp(f"There is no dataset {key!r} for this company.")
    for reader in _readers:
        frame = reader(company_id, key, first, last)
        if frame is not None:
            return _typed(info.doc, frame)
    frame = _sets[key].read(company_id, first, last)
    if len(frame) > MOST_ROWS:
        raise NeedsHelp(TOO_MANY)
    return _typed(info.doc, frame)


def _typed(doc: DatasetDoc, frame: pd.DataFrame) -> pd.DataFrame:
    """Exactly the columns of the data file, in their kinds (money stays whole paise)."""
    frame = frame.reindex(columns=[each.key for each in doc.columns])
    for each in doc.columns:
        if each.kind == "date":
            frame[each.key] = pd.to_datetime(frame[each.key], errors="coerce")
        elif each.kind == "money":
            frame[each.key] = pd.to_numeric(frame[each.key], errors="coerce").astype("Int64")
        elif each.kind in ("number", "hours", "minutes", "percent"):
            frame[each.key] = pd.to_numeric(frame[each.key], errors="coerce").astype("float64")
        else:
            frame[each.key] = frame[each.key].astype("object")
    return frame.reset_index(drop=True)


def frame_from_table(doc: DatasetDoc, columns: list[str], rows: list[list[Any]]) -> pd.DataFrame:
    """A frame from rows that were given, not read (an exam case needs no records): the columns
    by their keys, the rows in that order. Money is whole paise, dates as ``2026-12-15``."""
    if len(rows) > MOST_ROWS:
        raise NeedsHelp(TOO_MANY)
    return _typed(doc, pd.DataFrame([list(each) for each in rows], columns=list(columns)))


def with_aliases(
    frame: pd.DataFrame, doc: DatasetDoc, alias_of: Callable[[str], str]
) -> pd.DataFrame:
    """The same frame with every person or business of a ``contact`` column replaced by its
    alias ("Customer A"), so nothing made from it names anyone (D68)."""
    frame = frame.copy()
    for each in doc.columns:
        if each.kind == "contact" and each.key in frame:
            frame[each.key] = frame[each.key].map(
                lambda value: alias_of(str(value)) if pd.notna(value) and str(value) else None
            )
    return frame


def values_of(frame: pd.DataFrame, column: str) -> list[str]:
    """The different values of a list column, the most common first, at most 30."""
    if column not in frame:
        return []
    counts = frame[column].dropna().astype(str).value_counts()
    return [str(each) for each in counts.index[:MOST_VALUES]]
