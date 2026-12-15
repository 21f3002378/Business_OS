"""The 55 stories of the research and what covers each one (S14-07)."""

import json
import re
from pathlib import Path

from app.config import BACKEND_DIR

FILE = json.loads((BACKEND_DIR / "evals" / "stories.json").read_text("utf-8"))
STORIES = FILE["stories"]
TESTS = Path(__file__).parent


def test_there_are_55_numbered_stories_each_with_a_known_status():
    assert [each["number"] for each in STORIES] == list(range(1, 56))
    assert {each["status"] for each in STORIES} <= {"tested", "missing", "does_not_fit"}
    assert all(each["line"] for each in STORIES)


def test_a_tested_story_names_a_test_that_exists():
    for each in STORIES:
        if each["status"] == "tested":
            name, _, function = each["test"].partition("::")
            source = (TESTS / name).read_text("utf-8")
            assert re.search(rf"^def {function}\(", source, re.M), each["number"]


def test_a_story_that_does_not_fit_says_why():
    for each in STORIES:
        if each["status"] != "tested":
            assert each["note"], each["number"]
