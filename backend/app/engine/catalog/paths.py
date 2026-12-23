"""Where the catalog is: every definition of the company as data (posts, abilities, workflows,
forms, texts, steps, checklists, ...). This is the only file that knows the folders; everything
else asks for a catalog by its name, so that a folder can move without a code change (S35-01).
Since S35-02 the folders are in ``backend/catalog/``.

``CATALOG_DIR`` in the environment changes the place of all of them. Nothing here imports the
rest of the app, so any module may use it.
"""

from __future__ import annotations

import os
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[3]
# The catalog names. Each one is the name of its folder in ``backend/catalog/``.
FOLDERS = [
    "agents",
    "abilities",
    "workflows",
    "forms",
    "texts",
    "steps",
    "checklists",
    "company",
    "templates",
    "people_skills",
    "hiring",
    "talk",
    "scenarios",
    "models",
    "credits",
    "video",
    "analysis",
    "teams",
    "research",
    "social",
]


def catalog_root() -> Path:
    """The folder that holds the catalog folders."""
    return Path(os.environ.get("CATALOG_DIR") or BACKEND_DIR / "catalog")


def catalog_dir(name: str) -> Path:
    """The folder of one catalog, like ``agents``. A name that is not known is refused."""
    if name not in FOLDERS:
        raise ValueError(f"There is no catalog called {name!r}. There are: {', '.join(FOLDERS)}.")
    return catalog_root() / name


def catalog_file(name: str, *parts: str) -> Path:
    """A file inside a catalog, like ``catalog_file("talk", "guide.json")``."""
    return catalog_dir(name).joinpath(*parts)
