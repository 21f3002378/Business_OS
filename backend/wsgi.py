"""Entry point for every process.

flask --app wsgi run --debug                          (web, development)
gunicorn -c gunicorn.conf.py wsgi:app                 (web, production)
celery -A wsgi.celery_app worker -Q interactive,background
celery -A wsgi.celery_app beat
"""

from dotenv import find_dotenv, load_dotenv

# Local development reads the repository's .env; real environment variables win.
load_dotenv(find_dotenv(usecwd=True))

from app import create_app  # noqa: E402

app = create_app()
celery_app = app.extensions["celery"]
