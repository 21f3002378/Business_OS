"""Work that employees of any business can do. Packs add the work of one industry."""

from app.core.task_kinds import register_task_kinds
from app.core.tools import register_tools


def load_workforce() -> None:
    from app.workforce import finance

    register_task_kinds(finance.FUNDS_CHECK_KIND)
    register_tools(finance.CASH_CHECK_TOOL)
