"""S35-01: one helper knows where the catalog is; nothing else builds a path to it."""

import re
from pathlib import Path

import pytest

from app.config import BACKEND_DIR
from app.engine.catalog.paths import FOLDERS, catalog_dir, catalog_file


def test_every_catalog_has_a_folder_with_files():
    for name in FOLDERS:
        folder = catalog_dir(name)
        assert folder.is_dir(), name
        assert any(folder.rglob("*.json")), name


def test_a_name_that_is_not_known_is_refused():
    with pytest.raises(ValueError, match="no catalog called 'nothing'"):
        catalog_dir("nothing")


def test_a_file_is_found_inside_its_catalog():
    assert catalog_file("talk", "guide.json").exists()


def test_the_environment_moves_the_whole_catalog(monkeypatch, tmp_path):
    monkeypatch.setenv("CATALOG_DIR", str(tmp_path))
    assert catalog_dir("agents").parent == tmp_path


OLD_FOLDERS = [
    "roles_data",
    "abilities_data",
    "playbooks_data",
    "forms_data",
    "texts_data",
    "steps_data",
    "checklists_data",
    "builder_data",
    "templates_data",
    "skills_data",
    "hiring_data",
    "talk_data",
    "scenarios_data",
    "models_data",
    "credits_data",
]


def test_no_module_builds_a_path_to_a_catalog_by_itself():
    """Only the helper knows the folders: no ``<name>_data`` in the code (a mention in a comment or
    a docstring is fine)."""
    old = re.compile("[\"'](?:{})[\"'/]".format("|".join(OLD_FOLDERS)))
    found = []
    for root in (BACKEND_DIR / "app", BACKEND_DIR / "tests"):
        for path in root.rglob("*.py"):
            if path.name in ("paths.py", "test_catalog_paths.py"):
                continue
            for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
                if old.search(line) and not line.lstrip().startswith("#"):
                    found.append(f"{path.relative_to(BACKEND_DIR)}:{number}: {line.strip()}")
    assert found == [], "\n".join(found)


def test_the_default_root_is_the_backend_folder():
    assert Path(catalog_dir("agents")).parent in (BACKEND_DIR, BACKEND_DIR / "catalog")
