-- Creates the local development role and databases. Safe to run more than once.
--
-- Docker: runs automatically on the first `docker compose up`.
-- Your own PostgreSQL server (run once, as a superuser such as postgres):
--   psql -h localhost -U postgres -f infra/init-db.sql
--
-- The password is for local development only. Never reuse it anywhere else.

DO $$
BEGIN
  IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'businessos') THEN
    CREATE ROLE businessos LOGIN PASSWORD 'businessos';
  END IF;
END
$$;

SELECT 'CREATE DATABASE businessos OWNER businessos'
WHERE NOT EXISTS (SELECT FROM pg_database WHERE datname = 'businessos')\gexec

SELECT 'CREATE DATABASE businessos_test OWNER businessos'
WHERE NOT EXISTS (SELECT FROM pg_database WHERE datname = 'businessos_test')\gexec
