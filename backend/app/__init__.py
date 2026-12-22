"""BusinessOS backend: the Flask application factory."""

from __future__ import annotations

import logging
from typing import Any

from flask import Flask
from werkzeug.middleware.proxy_fix import ProxyFix

from app.config import BACKEND_DIR, build_config


def create_app(env_name: str | None = None, overrides: dict[str, Any] | None = None) -> Flask:
    """Build the app. ``env_name`` defaults to APP_ENV; ``overrides`` is for tests."""
    app = Flask(__name__, static_folder=None)
    app.config.from_mapping(build_config(env_name))
    if overrides:
        app.config.update(overrides)

    _configure_logging(app)
    if app.config["PROXY_FIX"]:
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)

    from app import models  # noqa: F401  (registers every table)
    from app.api import register_api
    from app.api.spec import spec
    from app.cli import register_cli
    from app.core.errors import register_error_handlers
    from app.core.security.auth import init_security
    from app.extensions import csrf, db, migrate
    from app.packs import load_packs
    from app.scenarios import load_made_up_records
    from app.web import register_frontend
    from app.worker import celery_init_app
    from app.workforce import load_workforce

    load_workforce()
    load_packs()  # before the API and the migrations, so both see the packs' tables
    load_made_up_records()
    db.init_app(app)
    migrate.init_app(app, db, directory=str(BACKEND_DIR / "migrations"))
    csrf.init_app(app)
    init_security(app)
    register_error_handlers(app)
    register_api(app)
    if app.config["API_DOCS_ENABLED"]:
        spec.register(app)
    register_frontend(app)
    celery_init_app(app)
    register_cli(app)
    return app


def _configure_logging(app: Flask) -> None:
    level = getattr(logging, str(app.config["LOG_LEVEL"]).upper(), logging.INFO)
    logging.basicConfig(level=level, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    app.logger.setLevel(level)
    # Alembic announces each of its plugins at INFO on start-up
    logging.getLogger("alembic.runtime.plugins").setLevel(logging.WARNING)
    # One line per request with its full address; the gateway logs what matters
    for library in ("httpx", "httpx2", "anthropic"):
        logging.getLogger(library).setLevel(logging.WARNING)
