"""Try a post before it is added (sprint 25): its work once, on the records, saving nothing."""

from __future__ import annotations

from typing import Any

from app.core.task_kinds import TaskContext, TaskKind
from app.engine.catalog.employee_spec import TaskType
from app.services.company import posts
from app.workforce.hiring import practise


def run_practice(context: TaskContext) -> dict[str, Any]:
    key = context.input["post"]
    found = practise(context, posts.job_of(context.company_id, key))
    lines = [f"{each['title']}: {each['says']}" for each in found]
    return {
        "headline": " ".join(lines) or "There is nothing to try for this post yet.",
        "practice": [{k: each[k] for k in ("title", "ok", "says")} for each in found],
    }


POST_PRACTICE_KIND = TaskKind(
    posts.PRACTICE,
    run_practice,
    built_in=TaskType(key=posts.PRACTICE, title="Trying a post", tier="standard"),
    owner_only=True,
    replaces_older=False,
)
