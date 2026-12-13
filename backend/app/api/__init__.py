"""JSON API under /api/v1: one blueprint per module (plan/conventions.md)."""

from __future__ import annotations

from flask import Flask

API_PREFIX = "/api/v1"


def register_api(app: Flask) -> None:
    from app.api import (
        account,
        companies,
        contacts,
        control,
        health,
        hiring,
        ledger,
        members,
        org,
        overview,
        tasks,
        templates,
    )
    from app.core.packs import registered_packs

    core = (
        health,
        account,
        templates,
        companies,
        org,
        overview,
        contacts,
        ledger,
        members,
        tasks,
        control,
        hiring,
    )
    for module in core:
        app.register_blueprint(module.bp, url_prefix=API_PREFIX)
    for pack in registered_packs().values():
        for blueprint in pack.blueprints:
            app.register_blueprint(blueprint, url_prefix=API_PREFIX)
