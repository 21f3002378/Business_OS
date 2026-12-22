"""One error format for unknown routes; the built Vue app is served from the same origin."""

from app import create_app


def test_an_unknown_api_route_is_a_json_404(client):
    response = client.get("/api/v1/no-such-thing")

    assert response.status_code == 404
    assert response.get_json() == {
        "error": {"code": "not_found", "message": "We could not find that."}
    }


def test_a_wrong_method_is_a_json_405(client):
    response = client.delete("/api/v1/health")

    assert response.status_code == 405
    assert response.get_json()["error"]["code"] == "method_not_allowed"


def test_the_api_docs_are_served_outside_production(client):
    spec = client.get("/apidoc/openapi.json")

    assert spec.status_code == 200
    paths = spec.get_json()["paths"]
    assert "/api/v1/companies" in paths
    assert "/api/v1/companies/{company_id}/org/graph" in paths
    assert client.get("/apidoc/swagger/").status_code == 200


def test_the_built_frontend_is_served_with_a_history_fallback(tmp_path, clean_db):
    dist = tmp_path / "dist"
    (dist / "assets").mkdir(parents=True)
    (dist / "index.html").write_text("<!doctype html><div id=app></div>", encoding="utf-8")
    (dist / "assets" / "app-1a2b3c.js").write_text("console.log('hi')", encoding="utf-8")
    client = create_app("testing", overrides={"FRONTEND_DIST_DIR": str(dist)}).test_client()

    home = client.get("/")
    assert home.status_code == 200 and b"<div id=app>" in home.data

    deep_link = client.get("/company")
    assert deep_link.status_code == 200 and b"<div id=app>" in deep_link.data

    asset = client.get("/assets/app-1a2b3c.js")
    assert asset.status_code == 200
    assert asset.cache_control.max_age == 365 * 24 * 3600

    api_miss = client.get("/api/v1/nope")
    assert api_miss.status_code == 404 and api_miss.is_json
