"""Where the catalog is: every definition of the company as data (posts, abilities, workflows,
forms, texts, steps, checklists, ...). This is the only file that knows the folders; everything
else asks for a catalog by its name, so that a folder can move without a code change (S35-01).

``CATALOG_DIR`` in the environment changes the place of all of them. Nothing here imports the
rest of the app, so any module may use it.
"""

from __future__ import annotations

import os
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[3]
# The catalog name -> its folder. Sprint 35 (S35-02) moves the folders under ``catalog/``
# and these become plain names.
FOLDERS = {
    "agents": "roles_data",
    "abilities": "abilities_data",
    "workflows": "playbooks_data",
    "forms": "forms_data",
    "texts": "texts_data",
    "steps": "steps_data",
    "checklists": "checklists_data",
    "company": "builder_data",
    "templates": "templates_data",
    "people_skills": "skills_data",
    "hiring": "hiring_data",
    "talk": "talk_data",
    "scenarios": "scenarios_data",
    "models": "models_data",
    "credits": "credits_data",
}


def catalog_root() -> Path:
    """The folder that holds the catalog folders."""
    return Path(os.environ.get("CATALOG_DIR") or BACKEND_DIR)


def catalog_dir(name: str) -> Path:
    """The folder of one catalog, like ``agents``. A name that is not known is refused."""
    try:
        return catalog_root() / FOLDERS[name]
    except KeyError:
        raise ValueError(
            f"There is no catalog called {name!r}. There are: {', '.join(FOLDERS)}."
        ) from None


def catalog_file(name: str, *parts: str) -> Path:
    """A file inside a catalog, like ``catalog_file("talk", "guide.json")``."""
    return catalog_dir(name).joinpath(*parts)
