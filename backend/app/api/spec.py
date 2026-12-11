"""SpecTree: one decorator validates each route and documents it at /apidoc/swagger/."""

from __future__ import annotations

import json
from typing import Any

from spectree import SpecTree

from app.api.schemas import ErrorOut
from app.core.errors import HTTP_ERRORS, error_body


def _validation_error_body(request: Any, response: Any, error: Any, instance: Any, adapter: Any):
    """Rewrite SpecTree's 422 body into our error format (runs before the 422 is sent)."""
    if error is None or response is None:
        return
    fields = []
    for item in adapter.validation_errors(error):
        location = ".".join(str(part) for part in item.get("loc", ())) or "body"
        fields.append({"field": location, "message": item.get("msg", "Not valid.")})
    code, message = HTTP_ERRORS[422]
    response.set_data(json.dumps(error_body(code, message, fields)))
    response.mimetype = "application/json"


spec = SpecTree(
    "flask",
    title="BusinessOS API",
    version="v1",
    path="apidoc",
    # Read validated bodies from request.context.json (sprint 1 pitfall notes)
    annotations=False,
    before=_validation_error_body,
    validation_error_model=ErrorOut,
)
