"""The Scenario Kit: made-up businesses with consistent history (design-v3 section 12).

It is a tool on top of the app, not part of the core: it may use packs, and nothing in
the core or in a pack imports it. ``load_made_up_records`` adds the one kind of work that fills
a described sample company.
"""


def load_made_up_records() -> None:
    from app.core.task_kinds import register_task_kinds
    from app.scenarios.made_up import FILL_RECORDS_KIND

    register_task_kinds(FILL_RECORDS_KIND)
