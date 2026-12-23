"""JSON API under /api/v1: one blueprint per module (plan/conventions.md)."""

from __future__ import annotations

from flask import Flask

API_PREFIX = "/api/v1"


def register_api(app: Flask) -> None:
    from app.api import (
        account,
        admin,
        agreement,
        analysis,
        builder,
        chat,
        companies,
        contacts,
        control,
        conversations,
        data,
        definitions,
        files,
        first_steps,
        forms,
        health,
        hiring,
        importing,
        ledger,
        lists,
        live,
        made_up,
        management,
        media,
        members,
        org,
        overview,
        people,
        people_work,
        posts,
        push,
        report,
        research,
        skill_packs,
        talk,
        tasks,
        teams,
        templates,
        use,
        wallet,
        writing,
    )
    from app.engine.packs import registered_packs

    core = (
        health,
        account,
        templates,
        companies,
        builder,
        org,
        live,
        overview,
        contacts,
        ledger,
        importing,
        agreement,
        members,
        tasks,
        control,
        conversations,
        talk,
        hiring,
        made_up,
        writing,
        people,
        people_work,
        chat,
        posts,
        first_steps,
        admin,
        wallet,
        data,
        report,
        push,
        skill_packs,
        use,
        lists,
        files,
        forms,
        media,
        analysis,
        research,
        teams,
        management,
        definitions,
    )
    for module in core:
        app.register_blueprint(module.bp, url_prefix=API_PREFIX)
    for pack in registered_packs().values():
        for blueprint in pack.blueprints:
            app.register_blueprint(blueprint, url_prefix=API_PREFIX)
