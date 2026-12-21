"""S1-04: the schema comes only from migrations, and they match the models."""

from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from flask_migrate import downgrade, upgrade
from sqlalchemy import inspect

from app.extensions import db


def test_models_and_migrations_agree(app):
    """Fails when a model changes without a migration (flask --app wsgi db migrate)."""
    with app.app_context(), db.engine.connect() as connection:
        context = MigrationContext.configure(connection, opts={"compare_type": True})
        differences = compare_metadata(context, db.metadata)

    assert differences == []


def test_migrations_downgrade_and_upgrade_cleanly(app):
    with app.app_context():
        downgrade(revision="base")
        assert set(inspect(db.engine).get_table_names()) <= {"alembic_version"}

        upgrade()
        tables = set(inspect(db.engine).get_table_names())

    expected = {table.name for table in db.metadata.sorted_tables}
    assert expected <= tables
