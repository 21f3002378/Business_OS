"""Whether the AI may read what belongs to a company (decision D27).

Asks no model: it only looks at the settings. So the app can offer the way without AI before
anything is sent.
"""

from __future__ import annotations

import uuid

from app import gateway
from app.core.employee_spec import Tier


def ai_may_read(company_id: uuid.UUID, tier: Tier) -> bool:
    return gateway.some_model_may_read(company_id, tier)
