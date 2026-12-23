"""Work that employees of any business can do. Packs add the work of one industry."""

from app.core.task_kinds import register_task_kinds
from app.engine.tools.registry import register_actions, register_tools


def load_abilities() -> None:
    """The parts that AI posts are made of (D174). Job files that use them load after this."""
    from app.engine.abilities import (
        analyse,
        answer,
        chase,
        check,
        choose,
        fill_form,
        pick_moments,
        pick_parts,
        pick_picture,
        pick_posts,
        pick_sections,
        pick_shots,
        plan_steps,
        propose,
        register_abilities,
        sort,
        write,
    )

    register_abilities(
        fill_form.register_ability,
        write.register_ability,
        plan_steps.register_ability,
        check.register_ability,
        chase.register_ability,
        sort.register_ability,
        answer.register_ability,
        choose.register_ability,
        pick_parts.register_ability,
        pick_moments.register_ability,
        pick_picture.register_ability,
        pick_sections.register_ability,
        pick_shots.register_ability,
        analyse.register_ability,
        propose.register_ability,
        pick_posts.register_ability,
    )


def load_workforce() -> None:
    from app.core.looks import register_looks
    from app.workforce import (
        analyst,
        brief,
        company_builder,
        finance,
        hiring,
        job_feedback,
        management,
        money_report,
        own_exam,
        post_practice,
        price_check,
        reminders,
        talk,
        talk_looks,
        tool_maker,
    )

    register_task_kinds(
        finance.FUNDS_CHECK_KIND,
        money_report.MONEY_REPORT_KIND,
        reminders.PAYMENT_REMINDERS_KIND,
        hiring.HIRE_KIND,
        brief.MORNING_BRIEF_KIND,
        company_builder.PLAN_COMPANY_KIND,
        talk.TALK_KIND,
        job_feedback.JOB_FEEDBACK_KIND,
        post_practice.POST_PRACTICE_KIND,
        analyst.WEEKLY_NUMBERS_KIND,
        price_check.PRICE_CHECK_KIND,
        tool_maker.DESIGN_LIST_KIND,
        management.MANAGE_KIND,
        own_exam.OWN_EXAM_KIND,
    )
    # The weekly look's machine steps: the week's numbers and the health of each team (S45-03)
    management.register_jobs()
    # The abilities read a company's own lists through the versions service (S47-03)
    from app.services.company import definitions

    definitions.register()
    # The owner's own posts: the strict check of a design and the receiver ``own.result`` (S47-06)
    from app.services.company import own_posts

    own_posts.register()
    register_tools(
        finance.CASH_CHECK_TOOL, money_report.MONEY_SUMMARY_TOOL, reminders.LATE_PAYMENTS_TOOL
    )
    register_actions(
        reminders.NOTE_REMINDERS_ACTION, hiring.HIRE_ACTION, tool_maker.SAVE_LIST_ACTION
    )
    register_looks(*talk_looks.CORE_LOOKS)
    load_abilities()
    # The tables of the analysis that belong to the core (sprint 44)
    from app.engine.tools.analysis import core_sets
    from app.engine.tools.analysis.datasets import register_datasets

    register_datasets(*core_sets.CORE)
    from app.services.records import sheets

    sheets.register()
    from app.engine.tools.receivers import register_receivers
    from app.services.company import management as proposals
    from app.services.company import research, team_setup
    from app.services.records import analysis

    register_receivers(
        analysis.RECEIVER, research.RECEIVER, proposals.RECEIVER, team_setup.RECEIVER
    )
