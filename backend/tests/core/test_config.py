"""S1-02: configuration comes only from environment variables."""

import pytest

from app import create_app
from app.config import ConfigError, build_config, normalize_database_url

VALID = {
    "SECRET_KEY": "a-real-production-secret",
    "SECURITY_PASSWORD_SALT": "a-real-production-salt",
    "DATABASE_URL": "postgresql+psycopg://user:pass@db.internal:5432/businessos",
    "REDIS_URL": "redis://redis.internal:6379/0",
}


@pytest.fixture
def production_env(monkeypatch):
    for name, value in VALID.items():
        monkeypatch.setenv(name, value)
    return monkeypatch


@pytest.mark.parametrize("missing", ["SECRET_KEY", "SECURITY_PASSWORD_SALT", "DATABASE_URL"])
def test_production_refuses_to_start_without_a_required_setting(production_env, missing):
    production_env.delenv(missing)
    with pytest.raises(ConfigError, match=missing):
        build_config("production")


def test_production_app_fails_fast_without_secrets(production_env):
    production_env.delenv("SECRET_KEY")
    production_env.delenv("SECURITY_PASSWORD_SALT")
    with pytest.raises(ConfigError, match="SECRET_KEY, SECURITY_PASSWORD_SALT"):
        create_app("production")


def test_blank_values_count_as_missing(production_env):
    production_env.setenv("SECRET_KEY", "   ")
    with pytest.raises(ConfigError, match="SECRET_KEY"):
        build_config("production")


def test_production_refuses_the_example_secrets(production_env):
    production_env.setenv("SECRET_KEY", "change-me-local-secret-key")
    with pytest.raises(ConfigError, match="example values"):
        build_config("production")


def test_production_settings_are_secure(production_env):
    config = build_config("production")
    assert config["SESSION_COOKIE_SECURE"] is True
    assert config["SESSION_COOKIE_HTTPONLY"] is True
    assert config["SESSION_COOKIE_SAMESITE"] == "Lax"
    assert config["SECURITY_CSRF_COOKIE"]["secure"] is True
    assert config["API_DOCS_ENABLED"] is False
    assert config["PROXY_FIX"] is True
    assert config["SECURITY_PASSWORD_HASH"] == "argon2"


def test_unset_app_env_means_production(production_env):
    production_env.delenv("APP_ENV", raising=False)
    assert build_config()["APP_ENV"] == "production"


def test_testing_uses_the_test_database(production_env):
    production_env.setenv("TEST_DATABASE_URL", "postgresql+psycopg://u:p@localhost/businessos_test")
    config = build_config("testing")
    assert config["SQLALCHEMY_DATABASE_URI"].endswith("/businessos_test")


def test_unknown_environment_is_refused(production_env):
    with pytest.raises(ConfigError, match="APP_ENV"):
        build_config("staging")


@pytest.mark.parametrize(
    "given, expected",
    [
        ("postgres://u:p@host:5432/db", "postgresql+psycopg://u:p@host:5432/db"),
        ("postgresql://u:p@host/db", "postgresql+psycopg://u:p@host/db"),
        ("postgresql+psycopg://u:p@host/db", "postgresql+psycopg://u:p@host/db"),
    ],
)
def test_platform_database_urls_get_the_psycopg_driver(given, expected):
    assert normalize_database_url(given) == expected


def test_celery_settings_follow_the_design(production_env):
    celery = build_config("production")["CELERY"]
    assert celery["task_ignore_result"] is True
    assert celery["task_acks_late"] is True
    assert celery["worker_prefetch_multiplier"] == 1
    assert {queue.name for queue in celery["task_queues"]} == {"interactive", "background", "media"}
    tick = celery["beat_schedule"]["tick-every-minute"]
    assert tick == {"task": "businessos.tick", "schedule": 60.0}


def test_each_queue_has_its_own_exchange_and_routing_key(production_env):
    """Shared bindings would deliver a job routed to one queue into both."""
    queues = build_config("production")["CELERY"]["task_queues"]

    for queue in queues:
        assert queue.exchange.name == queue.name
        assert queue.routing_key == queue.name
