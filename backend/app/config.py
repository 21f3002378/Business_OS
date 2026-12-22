"""Application settings, read only from environment variables.

Nothing secret, no URLs and no model names live in code (plan/conventions.md).
Locally the values come from the repository's `.env` file; on the hosting
platform they are set as service variables.
"""

from __future__ import annotations

import hashlib
import os
from datetime import timedelta
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

from kombu import Exchange, Queue

from app.engine.catalog.paths import catalog_dir

# Each queue gets its own exchange and routing key. Without them Celery binds every
# declared queue to the default exchange and key, and a job routed to one queue
# would be delivered to both.
CELERY_QUEUES = (
    Queue("interactive", Exchange("interactive", type="direct"), routing_key="interactive"),
    Queue("background", Exchange("background", type="direct"), routing_key="background"),
    # Media work: one at a time, on a machine that can do it (sprint 37)
    Queue("media", Exchange("media", type="direct"), routing_key="media"),
)

BACKEND_DIR = Path(__file__).resolve().parent.parent
REPO_DIR = BACKEND_DIR.parent
MODELS_DATA_DIR = catalog_dir("models")

ENVIRONMENTS = ("development", "testing", "production")
EXAMPLE_PREFIX = "change-me"


class ConfigError(RuntimeError):
    """Raised at start-up when required settings are missing or unsafe."""


def env(name: str, default: str | None = None) -> str | None:
    """Return an environment variable, treating blank values as missing."""
    value = os.environ.get(name)
    if value is None or not value.strip():
        return default
    return value.strip()


def env_int(name: str, default: int) -> int:
    value = env(name)
    if value is None:
        return default
    try:
        number = int(value)
    except ValueError as error:
        raise ConfigError(f"{name} must be a whole number, not {value!r}.") from error
    if number < 0:
        raise ConfigError(f"{name} cannot be below zero.")
    return number


def env_usd(name: str, default: str) -> int:
    """An amount in US dollars, as millionths of a dollar."""
    value = env(name, default)
    try:
        micros = Decimal(value) * 1_000_000
    except InvalidOperation as error:
        raise ConfigError(f"{name} must be an amount such as 0.25, not {value!r}.") from error
    if not micros.is_finite() or micros < 0:
        raise ConfigError(f"{name} must be an amount of zero or more.")
    return int(micros)


def env_choice(name: str, choices: tuple[str, ...]) -> str:
    """One of ``choices``; the first one is the default."""
    value = env(name, choices[0])
    if value not in choices:
        raise ConfigError(f"{name} must be one of {', '.join(choices)}, not {value!r}.")
    return value


def normalize_database_url(url: str) -> str:
    """Hosting platforms hand out postgres:// URLs; SQLAlchemy needs the psycopg 3 driver."""
    for prefix in ("postgres://", "postgresql://"):
        if url.startswith(prefix):
            return "postgresql+psycopg://" + url[len(prefix) :]
    return url


def build_config(env_name: str | None = None) -> dict[str, Any]:
    """Build the Flask config for one environment, or raise ConfigError."""
    env_name = env_name or env("APP_ENV", "production")
    if env_name not in ENVIRONMENTS:
        raise ConfigError(f"APP_ENV must be one of {', '.join(ENVIRONMENTS)}, not {env_name!r}.")
    is_production = env_name == "production"

    database_var = "TEST_DATABASE_URL" if env_name == "testing" else "DATABASE_URL"
    required = ["SECRET_KEY", "SECURITY_PASSWORD_SALT", database_var, "REDIS_URL"]
    missing = [name for name in required if not env(name)]
    if missing:
        raise ConfigError(
            "Missing required environment variables: "
            + ", ".join(missing)
            + ". Copy .env.example to .env for local development."
        )
    if is_production:
        unsafe = [
            name
            for name in ("SECRET_KEY", "SECURITY_PASSWORD_SALT")
            if env(name, "").startswith(EXAMPLE_PREFIX)
        ]
        if unsafe:
            raise ConfigError(
                "Production cannot use the example values for: " + ", ".join(unsafe) + "."
            )

    redis_url = env("REDIS_URL")
    # Tests run against the developer's Redis server; their jobs must never reach its worker
    broker_url = "memory://" if env_name == "testing" else redis_url
    # Tests use the stand-in model, whatever ``.env`` chooses for the app
    routes = env("MODEL_ROUTES_FILE", "routes.json")
    if env_name == "testing":
        routes = "fake_routes.json"
    return {
        "APP_ENV": env_name,
        "TESTING": env_name == "testing",
        "SECRET_KEY": env("SECRET_KEY"),
        "LOG_LEVEL": env("LOG_LEVEL", "INFO"),
        # Database
        "SQLALCHEMY_DATABASE_URI": normalize_database_url(env(database_var)),
        "SQLALCHEMY_ENGINE_OPTIONS": {"pool_pre_ping": True},
        # Redis: Celery broker now, live updates (pub/sub) from sprint 6
        "REDIS_URL": redis_url,
        # Files and folders
        "TEMPLATES_DATA_DIR": env("TEMPLATES_DATA_DIR", str(catalog_dir("templates"))),
        "ROLES_DATA_DIR": env("ROLES_DATA_DIR", str(catalog_dir("agents"))),
        "BUILDER_DATA_DIR": env("BUILDER_DATA_DIR", str(catalog_dir("company"))),
        "HIRING_DATA_DIR": env("HIRING_DATA_DIR", str(catalog_dir("hiring"))),
        # Media files of clients: big, so they live in a folder, not the database (sprint 37)
        "MEDIA_DIR": env("MEDIA_DIR", str(BACKEND_DIR / "instance" / "media")),
        "MEDIA_MAX_FILE_MB": env_int("MEDIA_MAX_FILE_MB", 4096),
        "MEDIA_MAX_COMPANY_GB": env_int("MEDIA_MAX_COMPANY_GB", 20),
        "MEDIA_KEEP_DAYS": env_int("MEDIA_KEEP_DAYS", 7),
        "MEDIA_FONT_DIR": env("MEDIA_FONT_DIR", ""),
        "MEDIA_FACE_MODEL": env("MEDIA_FACE_MODEL", ""),
        "MEDIA_MAX_DAYS_OPEN": env_int("MEDIA_MAX_DAYS_OPEN", 60),
        # The public link for the client's review is built but off until the app is online (D191)
        "VIDEO_REVIEW_LINK_ON": env_int("VIDEO_REVIEW_LINK_ON", 0) == 1,
        "VIDEO_REVIEW_LINK_DAYS": env_int("VIDEO_REVIEW_LINK_DAYS", 14),
        "VIDEO_REVIEW_PER_HOUR": env_int("VIDEO_REVIEW_PER_HOUR", 120),
        "FFMPEG_PATH": env("FFMPEG_PATH"),
        "WHISPER_MODEL": env("WHISPER_MODEL", "auto"),
        "WHISPER_PYTHON": env("WHISPER_PYTHON"),
        "ELEVENLABS_API_KEY": env("ELEVENLABS_API_KEY"),
        "ELEVENLABS_STT_MODEL": env("ELEVENLABS_STT_MODEL", "scribe_v2"),
        "VOICE_ENGINE": env_choice("VOICE_ENGINE", ("auto", "local", "elevenlabs", "off")),
        "VOICE_PYTHON": env("VOICE_PYTHON"),
        "VOICE_DEVICE": env_choice("VOICE_DEVICE", ("auto", "cpu", "cuda")),
        "ELEVENLABS_STANDARD_VOICE_ID": env("ELEVENLABS_STANDARD_VOICE_ID"),
        "ELEVENLABS_TTS_MODEL": env("ELEVENLABS_TTS_MODEL"),
        "WORKFLOWS_DATA_DIR": env("WORKFLOWS_DATA_DIR", str(catalog_dir("workflows"))),
        "SCENARIOS_DATA_DIR": env("SCENARIOS_DATA_DIR", str(catalog_dir("scenarios"))),
        "CREDITS_DATA_DIR": env("CREDITS_DATA_DIR", str(catalog_dir("credits"))),
        "SKILLS_DATA_DIR": env("SKILLS_DATA_DIR", str(catalog_dir("people_skills"))),
        "FRONTEND_DIST_DIR": env("FRONTEND_DIST_DIR", str(REPO_DIR / "frontend" / "dist")),
        # The API docs page is for development and sample workspaces only
        "API_DOCS_ENABLED": not is_production,
        # Behind the hosting platform's proxy, trust one hop of X-Forwarded-* headers
        "PROXY_FIX": is_production,
        # Session cookie: HttpOnly, SameSite=Lax, Secure over HTTPS
        "SESSION_COOKIE_HTTPONLY": True,
        "SESSION_COOKIE_SAMESITE": "Lax",
        "SESSION_COOKIE_SECURE": is_production,
        "REMEMBER_COOKIE_HTTPONLY": True,
        "REMEMBER_COOKIE_SAMESITE": "Lax",
        "REMEMBER_COOKIE_SECURE": is_production,
        # Flask-WTF: CSRF is checked by Flask-Security per authentication mechanism
        "WTF_CSRF_CHECK_DEFAULT": False,
        "WTF_CSRF_TIME_LIMIT": None,
        # Flask-Security in single-page-app mode (design-v3 section 8)
        "SECURITY_PASSWORD_SALT": env("SECURITY_PASSWORD_SALT"),
        # The codes of the control room (sprint 13): one key, made from the secret of the app
        "SECURITY_TOTP_SECRETS": {
            "1": hashlib.sha256(f"totp:{env('SECRET_KEY')}".encode()).hexdigest()
        },
        "SECURITY_TOTP_ISSUER": "BusinessOS",
        "SECURITY_URL_PREFIX": "/api/v1/auth",
        "SECURITY_REDIRECT_BEHAVIOR": "spa",
        "SECURITY_FLASH_MESSAGES": False,
        "SECURITY_CSRF_PROTECT_MECHANISMS": ["session", "basic"],
        "SECURITY_CSRF_IGNORE_UNAUTH_ENDPOINTS": True,
        "SECURITY_CSRF_COOKIE_NAME": "XSRF-TOKEN",
        "SECURITY_CSRF_COOKIE": {"samesite": "Strict", "httponly": False, "secure": is_production},
        "SECURITY_CSRF_HEADER": "X-XSRF-Token",
        "SECURITY_RETURN_GENERIC_RESPONSES": True,
        "SECURITY_MSG_GENERIC_AUTHN_FAILED": (
            "That email and password do not match. Please try again.",
            "error",
        ),
        "SECURITY_PASSWORD_LENGTH_MIN": 10,
        # A login stays for 14 days of not being used; every use renews it (S14-09)
        "PERMANENT_SESSION_LIFETIME": timedelta(days=14),
        "SECURITY_TRACKABLE": True,
        "SECURITY_REGISTERABLE": False,
        "SECURITY_SEND_REGISTER_EMAIL": False,
        "SECURITY_EMAIL_VALIDATOR_ARGS": {"check_deliverability": False},
        # Tests hash with "plaintext" for speed; everything else uses argon2
        "SECURITY_PASSWORD_HASH": "plaintext" if env_name == "testing" else "argon2",
        # AI models (design-v3 section 7). Names and prices are in the routes file
        "MODEL_ROUTES_FILE": str(MODELS_DATA_DIR / routes),
        # Tests can never reach a real model: they do not even read the keys
        "GEMINI_API_KEY": None if env_name == "testing" else env("GEMINI_API_KEY"),
        "CLAUDE_API_KEY": None if env_name == "testing" else env("CLAUDE_API_KEY"),
        # Where the nightly copies go (an S3 bucket, for example Cloudflare R2). Only the server
        # has these; nothing is ever printed or logged (S15-03)
        "BACKUP_S3_ENDPOINT": None if env_name == "testing" else env("BACKUP_S3_ENDPOINT"),
        "BACKUP_S3_BUCKET": None if env_name == "testing" else env("BACKUP_S3_BUCKET"),
        "BACKUP_S3_KEY_ID": None if env_name == "testing" else env("BACKUP_S3_KEY_ID"),
        "BACKUP_S3_SECRET": None if env_name == "testing" else env("BACKUP_S3_SECRET"),
        # A notice on the phone (S15-07). Empty: the notice is off. Only the server has them
        "VAPID_PUBLIC_KEY": None if env_name == "testing" else env("VAPID_PUBLIC_KEY"),
        "VAPID_PRIVATE_KEY": None if env_name == "testing" else env("VAPID_PRIVATE_KEY"),
        "VAPID_SUBJECT": env("VAPID_SUBJECT", "mailto:admin@example.com"),
        "BACKUP_KEEP": env_int("BACKUP_KEEP", 14),
        # "all" also sends real companies; only with billing on (decision D27). With
        # "owner_agrees" the owner of each real company decides on a page (decision D68)
        "GEMINI_DATA_POLICY": env_choice("GEMINI_DATA_POLICY", ("sample_only", "all")),
        "CLAUDE_DATA_POLICY": env_choice(
            "CLAUDE_DATA_POLICY", ("owner_agrees", "sample_only", "all")
        ),
        # Our own limits, at the paid prices also while a provider is free (decision D26)
        "TASK_MAX_SECONDS": env_int("TASK_MAX_SECONDS", 300),
        "LIMIT_CALLS_PER_TASK": env_int("LIMIT_CALLS_PER_TASK", 8),
        "LIMIT_CALLS_PER_DAY": env_int("LIMIT_CALLS_PER_DAY", 100),
        "LIMIT_EMPLOYEE_DAY_MICROS": env_usd("LIMIT_EMPLOYEE_DAY_USD", "0.25"),
        "LIMIT_DAY_MICROS": env_usd("LIMIT_DAY_USD", "0.50"),
        "LIMIT_MONTH_MICROS": env_usd("LIMIT_MONTH_USD", "5"),
        # Celery: jobs carry only ids, PostgreSQL holds all state (design-v3 section 8)
        "CELERY": {
            "broker_url": broker_url,
            "broker_connection_retry_on_startup": True,
            # A web request must not hang when Redis is down: the job is sent again later
            "broker_transport_options": {"visibility_timeout": 3600, "socket_connect_timeout": 2},
            "task_ignore_result": True,
            "task_acks_late": True,
            "task_reject_on_worker_lost": True,
            "worker_prefetch_multiplier": 1,
            "task_time_limit": 360,
            "task_default_queue": "background",
            "task_default_exchange": "background",
            "task_default_routing_key": "background",
            "task_queues": CELERY_QUEUES,
            "task_routes": {
                "businessos.tick": {"queue": "background"},
                "businessos.media_cleanup": {"queue": "background"},
            },
            "beat_schedule": {
                "tick-every-minute": {"task": "businessos.tick", "schedule": 60.0},
                "media-cleanup-daily": {"task": "businessos.media_cleanup", "schedule": 86400.0},
            },
            "include": ["app.worker.tasks", "app.worker.media_tasks"],
        },
    }
