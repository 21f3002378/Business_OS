"""The Analyst: once a week, the numbers that matter (sprint 25).

Code adds up the money and reads the key numbers of the business. One call of the model writes
two or three sentences about the money, and every number in them is checked as in the money
report; a wrong one is replaced by the plain sentence from code (D31).
"""

from __future__ import annotations

from typing import Any

from app.core.task_kinds import TaskContext, TaskKind
from app.engine.steps import record
from app.services.company.companies import get_company
from app.services.talk.overview import key_numbers
from app.workforce.money_report import run_money_report

WEEKLY_NUMBERS = "an.weekly_numbers"


def run_weekly_numbers(context: TaskContext) -> dict[str, Any]:
    result = run_money_report(context)
    with record(context, "code", "read_key_numbers") as step:
        company = get_company(context.company_id)
        numbers = [
            {"label": each.label, "value": each.value, "unit": each.unit}
            for each in key_numbers(company, with_money=False)
        ]
        step.output = {"key_numbers": numbers}
    with record(context, "code", "charts") as step:
        from app.engine.packs import enabled_packs
        from app.services.records import analysis

        charts = analysis.weekly_charts(context, enabled_packs(context.company_id))
        step.output = {"charts": len(charts)}
    return result | {"key_numbers": numbers, "charts": charts}


WEEKLY_NUMBERS_KIND = TaskKind(
    WEEKLY_NUMBERS,
    run_weekly_numbers,
    step_labels={
        "add_up_money": "Added up the money of the week",
        "read_key_numbers": "Read the key numbers of the business",
        "charts": "Made the charts of the week",
    },
    owner_only=True,
)
