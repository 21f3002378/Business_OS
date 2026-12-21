"""Whether the AI may read what belongs to a company (decisions D27 and D68).

Asks no model: it only looks at the settings. So the app can offer the way without AI before
anything is sent.
"""

from __future__ import annotations

import uuid
from typing import Any

from app.engine import gateway
from app.engine.catalog.employee_spec import Tier
from app.engine.gateway.routes import Terms, levels_offered

__all__ = ["Terms", "ai_may_read", "has_agreed", "levels_offered", "terms_to_agree_with"]


def ai_may_read(company_id: uuid.UUID, tier: Tier) -> bool:
    return gateway.some_model_may_read(company_id, tier)


def terms_to_agree_with() -> Terms | None:
    """What the owner of a real company can agree to, if a service in use asks for it."""
    return gateway.terms_to_agree_with()


def has_agreed(settings: dict[str, Any], provider: str, version: int) -> bool:
    return gateway.has_agreed(settings, provider, version)
