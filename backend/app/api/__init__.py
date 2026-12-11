"""JSON API under /api/v1: one blueprint per module (plan/conventions.md)."""

from __future__ import annotations

from flask import Flask

API_PREFIX = "/api/v1"


def register_api(app: Flask) -> None:
    from app.api import account, companies, health, org, templates

    for module in (health, account, templates, companies, org):
        app.register_blueprint(module.bp, url_prefix=API_PREFIX)
