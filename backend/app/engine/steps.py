"""The record of a run: one row per tool call or calculation. The gateway adds its own."""

from __future__ import annotations

import time
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from typing import Any

from pydantic_core import to_jsonable_python

from app.core.task_kinds import TaskContext
from app.core.transaction import transaction
from app.extensions import db
from app.models.work import RunStep


@dataclass
class Step:
    """Filled in by the code inside ``with record(...)``."""

    output: dict[str, Any] | None = None
    error: str | None = None


@contextmanager
def record(
    context: TaskContext, kind: str, name: str, input: dict[str, Any] | None = None
) -> Iterator[Step]:
    """Time a piece of work and store it, also when it fails."""
    step = Step()
    started = time.monotonic()
    number = context.next_step()
    try:
        yield step
    except Exception as error:
        step.error = step.error or type(error).__name__
        db.session.rollback()
        raise
    finally:
        with transaction():
            db.session.add(
                RunStep(
                    id=uuid.uuid4(),
                    company_id=context.company_id,
                    run_id=context.run_id,
                    seq=number,
                    kind=kind,
                    name=name[:100],
                    input=to_jsonable_python(input),
                    output=to_jsonable_python(step.output),
                    error=step.error[:500] if step.error else None,
                    latency_ms=round((time.monotonic() - started) * 1000),
                    data_origin="system",
                )
            )
