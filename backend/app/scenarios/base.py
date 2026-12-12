"""Shared pieces of the Scenario Kit's file formats, and reading the files."""

from __future__ import annotations

from pathlib import Path
from typing import Annotated

from flask import current_app
from pydantic import BaseModel, ConfigDict, StringConstraints

from app.core.errors import ValidationFailedError

Key = Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9_]*$", max_length=64)]
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class ScenarioError(ValueError):
    """A scenario file is broken or does not make sense. CI loads every file."""


def data_dir(kind: str) -> Path:
    return Path(current_app.config["SCENARIOS_DATA_DIR"]) / kind


def read_file[Model: Strict](kind: str, key: str, model: type[Model]) -> Model:
    """Load ``<kind>/<key>.json`` as ``model``. The file name must match its key."""
    known = {path.stem: path for path in sorted(data_dir(kind).glob("*.json"))}
    if key not in known:
        raise ValidationFailedError(
            f"There is no {kind.rstrip('s')} called {key!r}. Choose one of: {', '.join(known)}."
        )
    try:
        loaded = model.model_validate_json(known[key].read_text(encoding="utf-8"))
    except ValueError as error:
        raise ScenarioError(f"{kind}/{key}.json is not valid: {error}") from error
    if loaded.key != key:
        raise ScenarioError(f"{kind}/{key}.json: the key {loaded.key!r} must match the file name")
    return loaded
