"""Gunicorn settings for the web process in production (design-v3 section 8).

Threaded workers: each open live stream (from sprint 2) holds one thread that mostly
sleeps, so a few processes with many threads serve many viewers. Values can be tuned
per host with environment variables. Gunicorn does not run on Windows; use
`flask --app wsgi run --debug` there.
"""

import os

bind = f"0.0.0.0:{os.environ.get('PORT', '8000')}"
worker_class = "gthread"
workers = int(os.environ.get("WEB_CONCURRENCY", "2"))
threads = int(os.environ.get("GUNICORN_THREADS", "50"))
timeout = int(os.environ.get("GUNICORN_TIMEOUT", "60"))
graceful_timeout = 30
keepalive = 5

accesslog = "-"
errorlog = "-"
loglevel = os.environ.get("LOG_LEVEL", "info").lower()
