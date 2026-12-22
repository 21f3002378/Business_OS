"""GET /api/v1/health: used by the hosting platform and by people debugging."""

from flask import Blueprint
from spectree import Response

from app.api.schemas import HealthOut
from app.api.spec import spec
from app.services.accounts.health import check_health

bp = Blueprint("health", __name__)


@bp.get("/health")
@spec.validate(resp=Response(HTTP_200=HealthOut, HTTP_503=HealthOut), tags=["System"])
def health():
    """Database and Redis status. 503 when either is down."""
    result = check_health()
    return HealthOut(**result), 200 if result["status"] == "ok" else 503
