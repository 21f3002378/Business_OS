"""The models page of the control room: which file is in use and what each model costs."""

from __future__ import annotations

from pathlib import Path

from flask import current_app

from app.engine.gateway.routes import load_routes
from app.services.accounts.control_room import by_model
from app.services.work.tasks import now_utc


def models(days: int = 30) -> dict:
    """Which models file is in use, each model with its price for a million words, the levels,
    and what was used. Never a key or an address."""
    path = Path(current_app.config["MODEL_ROUTES_FILE"])
    data = load_routes(path)
    today = now_utc().date()
    return {
        "file": path.name,
        "models": [
            {
                "model": name,
                "provider": model.provider,
                "local": data.providers[model.provider].local,
                "tokens_in_per_million": str(model.price_on(today).tokens_in),
                "tokens_out_per_million": str(model.price_on(today).tokens_out),
            }
            for name, model in data.models.items()
        ],
        "tiers": {tier: [route.model for route in routes] for tier, routes in data.tiers.items()},
        "levels": {
            level: {tier: [route.model for route in routes] for tier, routes in by_tier.items()}
            for level, by_tier in data.levels.items()
        },
        "used": by_model(days),
        "days": days,
    }
