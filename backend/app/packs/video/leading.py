"""The leader of the talking-head workflow: hands out the steps, then says where things stand.
No AI (S38-08)."""

from __future__ import annotations

from typing import Any

from app.core.task_kinds import HandOut, TaskContext, TaskKind
from app.engine.catalog.employee_spec import TaskType
from app.engine.workflows import next_parts

KEY = "video.edit"


def run_edit(context: TaskContext) -> dict[str, Any]:
    if not context.parts:
        raise HandOut(next_parts(context))
    done = [key for key, part in context.parts.items() if part.result is not None]
    return {"headline": f"The video is prepared: {len(done)} steps are done.", "steps": done}


EDIT_KIND = TaskKind(
    KEY,
    run_edit,
    built_in=TaskType(key=KEY, title="Making a video", tier="fast"),
    asks="Please make this video.",
)
